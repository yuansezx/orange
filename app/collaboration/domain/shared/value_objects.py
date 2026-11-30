from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.domain.value_objects import BaseEntityId
from app.collaboration.domain.shared.enums import GroupRoleEnum


class GroupId(BaseEntityId):
    pass


class GroupMemberId(BaseEntityId):
    pass


class GroupRelationId(BaseEntityId):
    pass


class GroupRelationRequestId(BaseEntityId):
    pass


class GroupResourceId(BaseEntityId):
    pass


class GroupScope(BaseModel):
    """用户在 collaboration 授权模型中的**组范围**（请求级解析结果）。

    由 `GroupScopeResolver.resolve_scope` 按直接成员 / owner 映射 / 参与关系一跳合成，
    **不做快照缓存**（成员与关系变动需尽快生效）。

    - `direct_group_ids`：用户具有**直接角色**的组（直接成员行，或该组的 user owner）；
    - `roles`：有效角色（直接 + owner 映射 + 参与关系，一跳）；
    - `participant_group_ids`：用户属于其 participants 多层读闭包的组（只读）。
    """

    model_config = ConfigDict(frozen=True)

    user_id: UUID
    direct_group_ids: frozenset[GroupId] = frozenset()
    participant_group_ids: frozenset[GroupId] = frozenset()
    roles: dict[GroupId, GroupRoleEnum] = Field(default_factory=dict)

    @property
    def effective_group_ids(self) -> frozenset[GroupId]:
        """有效成员身份（直接 + 一跳派生）——`group` 可见性判定用。"""
        return frozenset(self.roles)

    @property
    def governance_group_ids(self) -> frozenset[GroupId]:
        """有效角色 ≥ manager 的组——治理读 / 治理写判定用。"""
        return frozenset(
            group_id for group_id, role in self.roles.items()
            if role.rank >= GroupRoleEnum.MANAGER.rank
        )

    def get_role(self, group_id: GroupId) -> GroupRoleEnum | None:
        return self.roles.get(group_id)

    def is_direct_member(self, group_id: GroupId) -> bool:
        return group_id in self.direct_group_ids

    def is_participant(self, group_id: GroupId) -> bool:
        """用户是否属于该组的 participants 读闭包（多层）。"""
        return group_id in self.participant_group_ids

    def can_view(self, group_id: GroupId) -> bool:
        return group_id in self.effective_group_ids

    def can_govern(self, group_id: GroupId) -> bool:
        return group_id in self.governance_group_ids
