from datetime import UTC, datetime

from pydantic import field_validator

from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.collaboration.domain.group_join_request.exceptions import (
    InvalidGroupJoinRequestException,
    InvalidGroupJoinRequestStateException,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupJoinRequestId,
)
from app.contracts.iam import UserId
from app.core.domain.entities import AuditableEntity

JOIN_REQUEST_MESSAGE_MAX_LENGTH = 500


def _now() -> datetime:
    return datetime.now(UTC)


class GroupJoinRequest(AuditableEntity[UserId]):
    """用户申请加入协作组（`join_mode = approval` 时创建）。

    生命周期：

        pending ──accept──▶ accepted
           ├─reject─────▶ rejected
           ├─cancel─────▶ cancelled（申请人自己取消）
           └─invalidate─▶ invalidated（组解散 / 归档 / 关闭加入 / 已是成员 / 用户被删除）

    - 同一 `(group_id, user_id)` 同时只允许一条 pending：`active_key` 在 pending 时非空、
      终态置空，唯一索引兜底并发；终态后可重新申请（新行）；
    - `created_by` / `user_id` 都是申请人；`resolved_by` 记审批人或取消人。
    """

    id: GroupJoinRequestId
    group_id: GroupId
    user_id: UserId
    message: str | None = None
    status: GroupJoinRequestStatusEnum = GroupJoinRequestStatusEnum.PENDING
    # pending 时 = `{group_id}:{user_id}`（唯一），终态置空
    active_key: str | None = None
    invalid_reason: str | None = None
    resolved_at: datetime | None = None
    resolved_by: UserId | None = None

    @field_validator('message')
    @classmethod
    def _validate_message(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if len(value) > JOIN_REQUEST_MESSAGE_MAX_LENGTH:
            raise InvalidGroupJoinRequestException(
                f'申请说明不能超过 {JOIN_REQUEST_MESSAGE_MAX_LENGTH} 字')
        return value or None

    @classmethod
    def create(cls, *, group_id: GroupId, user_id: UserId, message: str | None,
               created_by: UserId) -> 'GroupJoinRequest':
        request = cls(
            id=GroupJoinRequestId.new(),
            group_id=group_id,
            user_id=user_id,
            message=message,
            status=GroupJoinRequestStatusEnum.PENDING,
            created_at=_now(),
            created_by=created_by,
        )
        request.active_key = request._active_key_value()
        return request

    @property
    def is_pending(self) -> bool:
        return self.status is GroupJoinRequestStatusEnum.PENDING

    @property
    def is_terminal(self) -> bool:
        return not self.is_pending

    def accept(self, operator_id: UserId) -> None:
        self._ensure_pending()
        self._resolve(GroupJoinRequestStatusEnum.ACCEPTED, operator_id)

    def reject(self, operator_id: UserId) -> None:
        self._ensure_pending()
        self._resolve(GroupJoinRequestStatusEnum.REJECTED, operator_id)

    def cancel(self, operator_id: UserId) -> None:
        self._ensure_pending()
        self._resolve(GroupJoinRequestStatusEnum.CANCELLED, operator_id)

    def invalidate(self, reason: str | None, operator_id: UserId | None) -> None:
        self._ensure_pending()
        self.status = GroupJoinRequestStatusEnum.INVALIDATED
        self.invalid_reason = reason
        self.active_key = None
        self.resolved_at = _now()
        self.resolved_by = operator_id
        self._stamp(operator_id)

    def _ensure_pending(self) -> None:
        if not self.is_pending:
            raise InvalidGroupJoinRequestStateException(
                f'当前状态 {self.status.value} 不允许该操作')

    def _resolve(self, status: GroupJoinRequestStatusEnum,
                 operator_id: UserId | None) -> None:
        self.status = status
        self.active_key = None
        self.resolved_at = _now()
        self.resolved_by = operator_id
        self._stamp(operator_id)

    def _active_key_value(self) -> str:
        return f'{self.group_id.value}:{self.user_id.value}'

    def _stamp(self, operator_id: UserId | None) -> None:
        self.updated_by = operator_id
        self.updated_at = _now()
