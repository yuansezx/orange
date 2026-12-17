from datetime import UTC, datetime

from pydantic import model_validator

from app.collaboration.domain.group_relation.exceptions import InvalidGroupRelationException
from app.collaboration.domain.shared.enums import GroupRelationRoleEnum
from app.collaboration.domain.shared.value_objects import GroupId, GroupRelationId
from app.contracts.iam import UserId
from app.core.domain.entities import AuditableEntity


def _now() -> datetime:
    return datetime.now(UTC)


class GroupRelation(AuditableEntity[UserId]):
    """参与关系边 `source → target`。

    source 的成员在 target 获得 `role` 作为**角色上限**；有效角色由 ReBAC 引擎
    沿 owner 组 / 参与关系链全图推导（多跳、可传递）。DB 只存这条直接事实：
    任意 group 对任意 group，N:M；`(source_group_id, target_group_id)` 唯一。
    移除 = 软删，重新添加时复活同一行。
    """

    id: GroupRelationId
    source_group_id: GroupId
    target_group_id: GroupId
    role: GroupRelationRoleEnum

    @model_validator(mode='after')
    def _check_not_self(self):
        if self.source_group_id == self.target_group_id:
            raise InvalidGroupRelationException('参与关系的 source 与 target 不能相同')
        return self

    @classmethod
    def create(cls, *, source_group_id: GroupId, target_group_id: GroupId,
               role: GroupRelationRoleEnum, created_by: UserId) -> 'GroupRelation':
        return cls(
            id=GroupRelationId.new(),
            source_group_id=source_group_id,
            target_group_id=target_group_id,
            role=role,
            created_by=created_by,
            created_at=_now(),
        )

    def change_role(self, role: GroupRelationRoleEnum, operator_id: UserId) -> None:
        self.role = role
        self._stamp(operator_id)

    def activate(self, role: GroupRelationRoleEnum, operator_id: UserId) -> None:
        """（重新）添加参与关系：设置角色、清删除痕迹、盖更新审计。"""
        self.role = role
        self.deleted_at = None
        self.deleted_by = None
        self._stamp(operator_id)

    def delete(self, operator_id: UserId) -> None:
        """移除参与关系 = 软删；不动物理行。"""
        self.deleted_at = _now()
        self.deleted_by = operator_id
        self._stamp(operator_id)

    def restore(self, operator_id: UserId) -> None:
        """恢复随组解散一起软删的参与关系；保留原角色上限。"""
        self.deleted_at = None
        self.deleted_by = None
        self._stamp(operator_id)

    def _stamp(self, operator_id: UserId) -> None:
        self.updated_by = operator_id
        self.updated_at = _now()
