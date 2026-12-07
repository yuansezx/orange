from datetime import UTC, datetime
from uuid import UUID

from pydantic import model_validator

from app.core.domain.entities import AuditableEntity
from app.collaboration.domain.group_member.exceptions import InvalidGroupMemberRoleException
from app.collaboration.domain.shared.enums import GroupRoleEnum
from app.collaboration.domain.shared.value_objects import GroupId, GroupMemberId


def _now() -> datetime:
    return datetime.now(UTC)


class GroupMember(AuditableEntity[UUID]):
    """group 的直接成员。

    `(group_id, user_id)` 唯一；移除 = 软删，重新添加时**复活同一行**（不新插）。
    直接成员角色只能是 manager / member / guest（只读访客）——owner 由 `Group.owner_*` 单独表达。
    """

    id: GroupMemberId
    group_id: GroupId
    user_id: UUID
    role: GroupRoleEnum

    @model_validator(mode='after')
    def _check_role(self):
        if self.role is GroupRoleEnum.OWNER:
            raise InvalidGroupMemberRoleException('owner 不能作为直接成员角色授予')
        return self

    @classmethod
    def create(cls, *, group_id: GroupId, user_id: UUID, role: GroupRoleEnum,
               created_by: UUID) -> 'GroupMember':
        return cls(
            id=GroupMemberId.new(),
            group_id=group_id,
            user_id=user_id,
            role=role,
            created_by=created_by,
            created_at=_now(),
        )

    def change_role(self, role: GroupRoleEnum, operator_id: UUID) -> None:
        self._set_role(role)
        self._stamp(operator_id)

    def activate(self, role: GroupRoleEnum, operator_id: UUID) -> None:
        """（重新）添加成员：设置角色、清删除痕迹、盖更新审计。"""
        self._set_role(role)
        self.deleted_at = None
        self.deleted_by = None
        self._stamp(operator_id)

    def delete(self, operator_id: UUID) -> None:
        """移除成员 = 软删；不动物理行，重新添加时复活。"""
        self.deleted_at = _now()
        self.deleted_by = operator_id
        self._stamp(operator_id)

    def restore(self, operator_id: UUID) -> None:
        """恢复随组解散一起软删的成员；保留原角色。"""
        self.deleted_at = None
        self.deleted_by = None
        self._stamp(operator_id)

    def _set_role(self, role: GroupRoleEnum) -> None:
        if role is GroupRoleEnum.OWNER:
            raise InvalidGroupMemberRoleException('owner 不能作为直接成员角色授予')
        self.role = role

    def _stamp(self, operator_id: UUID) -> None:
        self.updated_by = operator_id
        self.updated_at = _now()
