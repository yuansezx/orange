from datetime import UTC, datetime
from uuid import UUID

from pydantic import model_validator

from app.collaboration.domain.group_resource_transfer.enums import (
    GroupResourceTransferStatusEnum,
)
from app.collaboration.domain.group_resource_transfer.exceptions import (
    InvalidGroupResourceTransferException,
    InvalidGroupResourceTransferStateException,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupResourceTransferId,
)
from app.contracts.iam import UserId
from app.core.domain.entities import AuditableEntity


def _now() -> datetime:
    return datetime.now(UTC)


class GroupResourceTransfer(AuditableEntity[UserId]):
    """资源跨组转移请求（一步审批）。

    生命周期：

        pending ──accept──▶ accepted
           ├─reject───────▶ rejected
           ├─cancel───────▶ cancelled
           └─invalidate───▶ invalidated（资源已删 / 已换组 / 组解散等）

    - 发起侧是资源当前归属组的 manager+，审批侧是目标组 manager+；
    - **collaboration 不搬资源**：通过后只发 `GroupResourceTransferApproved`，
      由模块改自己的归属组并回调 `upsert_group_resource` 收敛索引与引擎；
    - 同一资源只允许一条活跃请求：`active_key` 在 pending 时非空、终态时置空，
      唯一索引兜底并发。
    """

    id: GroupResourceTransferId
    module_code: str
    resource_type: str
    resource_id: UUID
    source_group_id: GroupId
    target_group_id: GroupId
    description: str | None = None
    status: GroupResourceTransferStatusEnum = GroupResourceTransferStatusEnum.PENDING
    # pending 时 = 资源引用键（唯一），终态置空；用于「一资源一条活跃请求」
    active_key: str | None = None
    invalid_reason: str | None = None
    resolved_at: datetime | None = None
    resolved_by: UserId | None = None

    @model_validator(mode='after')
    def _check_not_self(self):
        if self.source_group_id == self.target_group_id:
            raise InvalidGroupResourceTransferException('转移的源组与目标组不能相同')
        return self

    @property
    def resource_ref_key(self) -> str:
        return f'{self.module_code}/{self.resource_type}/{self.resource_id}'

    @property
    def is_active(self) -> bool:
        return self.status is GroupResourceTransferStatusEnum.PENDING

    @classmethod
    def create(cls, *, module_code: str, resource_type: str, resource_id: UUID,
               source_group_id: GroupId, target_group_id: GroupId,
               description: str | None, created_by: UserId) -> 'GroupResourceTransfer':
        request = cls(
            id=GroupResourceTransferId.new(),
            module_code=module_code,
            resource_type=resource_type,
            resource_id=resource_id,
            source_group_id=source_group_id,
            target_group_id=target_group_id,
            description=description,
            status=GroupResourceTransferStatusEnum.PENDING,
            created_at=_now(),
            created_by=created_by,
        )
        request.active_key = request.resource_ref_key
        return request

    def accept(self, operator_id: UserId) -> None:
        self._ensure_pending()
        self._resolve(GroupResourceTransferStatusEnum.ACCEPTED, operator_id)

    def reject(self, operator_id: UserId) -> None:
        self._ensure_pending()
        self._resolve(GroupResourceTransferStatusEnum.REJECTED, operator_id)

    def cancel(self, operator_id: UserId) -> None:
        self._ensure_pending()
        self._resolve(GroupResourceTransferStatusEnum.CANCELLED, operator_id)

    def invalidate(self, reason: str | None, operator_id: UserId | None) -> None:
        self._ensure_pending()
        self.status = GroupResourceTransferStatusEnum.INVALIDATED
        self.invalid_reason = reason
        self.active_key = None
        self.resolved_at = _now()
        self.resolved_by = operator_id
        self._stamp(operator_id)

    def _ensure_pending(self) -> None:
        if not self.is_active:
            raise InvalidGroupResourceTransferStateException(
                f'当前状态 {self.status.value} 不允许该操作')

    def _resolve(self, status: GroupResourceTransferStatusEnum,
                 operator_id: UserId | None) -> None:
        self.status = status
        self.active_key = None
        self.resolved_at = _now()
        self.resolved_by = operator_id
        self._stamp(operator_id)

    def _stamp(self, operator_id: UserId | None) -> None:
        self.updated_by = operator_id
        self.updated_at = _now()
