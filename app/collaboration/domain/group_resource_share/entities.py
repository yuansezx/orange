from datetime import UTC, datetime
from uuid import UUID

from app.collaboration.domain.group_resource_share.enums import (
    ResourceShareTargetKindEnum,
)
from app.collaboration.domain.shared.value_objects import GroupResourceShareId
from app.contracts.iam import UserId
from app.core.domain.entities import AuditableEntity


def _now() -> datetime:
    return datetime.now(UTC)


class GroupResourceShare(AuditableEntity[UserId]):
    """资源共享事实（引擎 `viewer_user` / `viewer_group` 的 DB 源）。

    - 共享是**本体可见**：只读、不传递；与资源 `visibility` 是两份独立事实；
    - 同一资源可共享给多个用户 / 组；`(module_code, resource_type, resource_id,
      target_kind, target_id)` 唯一；
    - 撤销 = 软删，重新共享时复活同一行。
    """

    id: GroupResourceShareId
    module_code: str
    resource_type: str
    resource_id: UUID
    target_kind: ResourceShareTargetKindEnum
    target_id: UUID

    @property
    def is_active(self) -> bool:
        return not self.is_deleted

    @classmethod
    def create(cls, *, module_code: str, resource_type: str, resource_id: UUID,
               target_kind: ResourceShareTargetKindEnum, target_id: UUID,
               created_by: UserId) -> 'GroupResourceShare':
        return cls(
            id=GroupResourceShareId.new(),
            module_code=module_code,
            resource_type=resource_type,
            resource_id=resource_id,
            target_kind=target_kind,
            target_id=target_id,
            created_at=_now(),
            created_by=created_by,
        )

    def revive(self, operator_id: UserId) -> None:
        """重新共享：清删除痕迹并盖更新审计。"""
        self.deleted_at = None
        self.deleted_by = None
        self._stamp(operator_id)

    def revoke(self, operator_id: UserId) -> None:
        """撤销共享 = 软删；幂等。"""
        if self.is_deleted:
            return
        self.deleted_at = _now()
        self.deleted_by = operator_id
        self._stamp(operator_id)

    def _stamp(self, operator_id: UserId) -> None:
        self.updated_by = operator_id
        self.updated_at = _now()
