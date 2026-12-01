"""group 领域的授权 / 生命周期规则。

- `GroupPermissionService`：角色 → capability 矩阵（角色只给能力，不带 data_scope）；
- `GroupVisibilityService`：group 模型下资源的用户侧可见性 / 写权判定（纯函数）；
- `GroupScopeResolver`：按仓储加载并解析有效角色、请求级 `GroupScope`、participants 闭包；
- `GroupOwnershipService`：owner 目标校验、owner 图 DAG、解散前的 owner 转让检查。
"""
from uuid import UUID

from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.exceptions import (
    GroupHasOwnedGroupsException,
    GroupOwnerCycleException,
    GroupOwnerTargetNotFoundException,
    GroupOwnerTargetNotMemberException,
    GroupPermissionDeniedException,
)
from app.collaboration.domain.group.repositories import GroupRepository
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.group_relation.repositories import GroupRelationRepository
from app.collaboration.domain.shared.enums import (
    GroupOwnerKindEnum,
    GroupRoleEnum,
    GroupVisibilityEnum,
)
from app.collaboration.domain.shared.services import derive_relation_role, max_role
from app.collaboration.domain.shared.value_objects import GroupId, GroupScope


class GroupPermissionService:
    """group 角色矩阵：`role × capability → bool`。

    设计口径（2026-11-28 确认；guest 2026-12-01）：
    - guest：只看组、退出（只读访客，不建资源、不共享、不改）；
    - member：看组、建 / 管自己的资源、复制、退出；
    - manager：+ 改组信息、增删 member、取消归档、管他人资源、共享、转移发起 / 审批；
    - owner：+ 任命 / 撤销 manager、归档、解散、转让 owner。
    彻底删除资源只在管理侧（`data_scope=ALL` + 审计），不属于组角色能力。
    """

    _CAPABILITIES: dict[GroupRoleEnum, frozenset[GroupCapabilityEnum]] = {
        GroupRoleEnum.GUEST: frozenset({
            GroupCapabilityEnum.GROUP_VIEW,
            GroupCapabilityEnum.GROUP_LEAVE,
        }),
        GroupRoleEnum.MEMBER: frozenset({
            GroupCapabilityEnum.GROUP_VIEW,
            GroupCapabilityEnum.GROUP_LEAVE,
            GroupCapabilityEnum.RESOURCE_CREATE,
            GroupCapabilityEnum.RESOURCE_MANAGE_OWN,
            GroupCapabilityEnum.RESOURCE_COPY,
        }),
        GroupRoleEnum.MANAGER: frozenset({
            GroupCapabilityEnum.GROUP_VIEW,
            GroupCapabilityEnum.GROUP_UPDATE,
            GroupCapabilityEnum.GROUP_MANAGE_MEMBERS,
            GroupCapabilityEnum.GROUP_MANAGE_RELATIONS,
            GroupCapabilityEnum.GROUP_UNARCHIVE,
            GroupCapabilityEnum.GROUP_LEAVE,
            GroupCapabilityEnum.RESOURCE_CREATE,
            GroupCapabilityEnum.RESOURCE_MANAGE_OWN,
            GroupCapabilityEnum.RESOURCE_MANAGE_ANY,
            GroupCapabilityEnum.RESOURCE_SHARE,
            GroupCapabilityEnum.RESOURCE_SHARE_GROUP,
            GroupCapabilityEnum.RESOURCE_TRANSFER_INITIATE,
            GroupCapabilityEnum.RESOURCE_TRANSFER_APPROVE,
            GroupCapabilityEnum.RESOURCE_COPY,
        }),
        GroupRoleEnum.OWNER: frozenset({
            GroupCapabilityEnum.GROUP_VIEW,
            GroupCapabilityEnum.GROUP_UPDATE,
            GroupCapabilityEnum.GROUP_MANAGE_MEMBERS,
            GroupCapabilityEnum.GROUP_MANAGE_MANAGERS,
            GroupCapabilityEnum.GROUP_MANAGE_RELATIONS,
            GroupCapabilityEnum.GROUP_ARCHIVE,
            GroupCapabilityEnum.GROUP_UNARCHIVE,
            GroupCapabilityEnum.GROUP_DISSOLVE,
            GroupCapabilityEnum.GROUP_TRANSFER_OWNER,
            GroupCapabilityEnum.GROUP_LEAVE,
            GroupCapabilityEnum.RESOURCE_CREATE,
            GroupCapabilityEnum.RESOURCE_MANAGE_OWN,
            GroupCapabilityEnum.RESOURCE_MANAGE_ANY,
            GroupCapabilityEnum.RESOURCE_SHARE,
            GroupCapabilityEnum.RESOURCE_SHARE_GROUP,
            GroupCapabilityEnum.RESOURCE_TRANSFER_INITIATE,
            GroupCapabilityEnum.RESOURCE_TRANSFER_APPROVE,
            GroupCapabilityEnum.RESOURCE_COPY,
        }),
    }

    @classmethod
    def can(cls, role: GroupRoleEnum | None,
            capability: GroupCapabilityEnum) -> bool:
        if role is None:
            return False
        return capability in cls._CAPABILITIES[role]

    @classmethod
    def require(cls, role: GroupRoleEnum | None,
                capability: GroupCapabilityEnum) -> None:
        if not cls.can(role, capability):
            raise GroupPermissionDeniedException(f'当前角色不具备能力：{capability.value}')


class GroupVisibilityService:
    """group 模型下资源（内容行）的读 / 写判定。

    读 = visibility ∩ scope；治理读（manager/owner）**绕过 visibility**；
    写 = 创建者 + 归属组 manager/owner（写不读 visibility）。
    """

    @staticmethod
    def can_view(*, visibility: GroupVisibilityEnum, creator_id: UUID,
                 group_id: GroupId, scope: GroupScope) -> bool:
        """纯用户侧可见性判定（不含治理读）。"""
        match visibility:
            case GroupVisibilityEnum.SELF:
                return creator_id == scope.user_id
            case GroupVisibilityEnum.GROUP:
                return scope.can_view(group_id)
            case GroupVisibilityEnum.PARTICIPANTS:
                return scope.is_participant(group_id)
        return False

    @staticmethod
    def can_read(*, visibility: GroupVisibilityEnum, creator_id: UUID,
                 group_id: GroupId, scope: GroupScope) -> bool:
        """用户侧读 = 治理读 ∨ visibility ∩ scope。"""
        return (scope.can_govern(group_id)
                or GroupVisibilityService.can_view(
                    visibility=visibility, creator_id=creator_id,
                    group_id=group_id, scope=scope))

    @staticmethod
    def can_write(*, creator_id: UUID, group_id: GroupId, scope: GroupScope) -> bool:
        """改 / 执行 / 软删 / 恢复：创建者，或归属组 manager/owner。"""
        return creator_id == scope.user_id or scope.can_govern(group_id)


class GroupScopeResolver:
    """解析用户在 group 授权模型中的有效角色与范围（实时，不做快照）。

    有效角色（一跳，不传递）：

        role(user, G) = max(
            直接 member(user, G),
            G.owner 是 user → OWNER，
            G.owner 是 group S 且 user 是 S 的直接成员 → min(OWNER, 在 S 的直接角色)，
            max over relation S→G where user 是 S 的直接成员:
                min(relation.role, 在 S 的直接角色),
        )

    注意：owner 映射与参与关系都只认**直接角色**——直接成员行，或该组的 user owner
    （owner 视为组内最高角色）；owner 是 group 时只取该 group 的直接成员，不再向上追溯。
    """

    def __init__(self, group_repo: GroupRepository,
                 member_repo: GroupMemberRepository,
                 relation_repo: GroupRelationRepository):
        self.group_repo = group_repo
        self.member_repo = member_repo
        self.relation_repo = relation_repo

    async def resolve_role(self, user_id: UUID, group_id: GroupId) -> GroupRoleEnum | None:
        """单组有效角色（不存在的组 → None）。"""
        group = await self.group_repo.get(group_id)
        if group is None:
            return None

        candidates: list[GroupRoleEnum | None] = [await self._direct_role(user_id, group)]

        # G.owner 是 group S：S 的直接角色（含 S 的 user owner）按 min(OWNER, ...) 映射
        if group.owner_group_id is not None:
            owner_group = await self.group_repo.get(group.owner_group_id)
            if owner_group is not None:
                candidates.append(await self._direct_role(user_id, owner_group))

        for relation in await self.relation_repo.get_by_target(group_id):
            source_group = await self.group_repo.get(relation.source_group_id)
            if source_group is None:
                continue
            source_role = await self._direct_role(user_id, source_group)
            derived = derive_relation_role(relation.role, source_role)
            if derived is not None:
                candidates.append(derived)

        return max_role(*candidates)

    async def resolve_scope(self, user_id: UUID) -> GroupScope:
        """解析请求级 `GroupScope`（直接 / 派生组、有效角色、participants 可达组）。"""
        direct_rows = await self.member_repo.get_by_user_id(user_id)
        direct_roles = {row.group_id: row.role for row in direct_rows}

        # 用户 owner 的组：owner 是组内最高角色，也算直接角色（不写成员行）
        for group in await self.group_repo.get_owned_by_user(user_id):
            direct_roles[group.id] = GroupRoleEnum.OWNER

        roles: dict[GroupId, GroupRoleEnum] = dict(direct_roles)
        if direct_roles:
            # 我有直接角色的组所 owner 的组：角色 = 我在 owner 组的直接角色
            for group in await self.group_repo.get_owned_by_groups(list(direct_roles)):
                owner_role = direct_roles.get(GroupId(group.owner_id))
                if owner_role is not None:
                    roles[group.id] = max_role(roles.get(group.id), owner_role)

            # 从我有直接角色的组出发的参与关系（一跳）
            for relation in await self.relation_repo.get_by_sources(list(direct_roles)):
                derived = derive_relation_role(
                    relation.role, direct_roles.get(relation.source_group_id))
                if derived is not None:
                    roles[relation.target_group_id] = max_role(
                        roles.get(relation.target_group_id), derived)

        participant_ids = await self._reachable_group_ids(set(direct_roles))
        return GroupScope(
            user_id=user_id,
            direct_group_ids=frozenset(direct_roles),
            participant_group_ids=frozenset(participant_ids),
            roles=roles,
        )

    async def resolve_participants(self, group_id: GroupId) -> set[UUID]:
        """`participants(G)`：G 的直接成员 + 所有经 S→…→G 可达的 S 的成员（只读闭包）。

        成员 = 直接成员行 + 该组的 user owner（owner 视为组内成员）；owner 是 group 时
        只取该 group 的直接成员，不再向上追溯。
        """
        source_ids = await self._reverse_reachable_group_ids({group_id})
        members = await self.member_repo.get_by_group_ids(list(source_ids))
        user_ids = {member.user_id for member in members}
        groups = await self.group_repo.get_by_ids(list(source_ids))
        user_ids |= {
            group.owner_id for group in groups
            if group.owner_kind is GroupOwnerKindEnum.USER
        }
        return user_ids

    async def _direct_role(self, user_id: UUID, group: Group) -> GroupRoleEnum | None:
        """用户在组内的直接角色：成员行角色，或该组的 user owner（OWNER）。

        不追溯 owner group 的成员——那是 owner 映射派生，不是直接成员（一跳）。
        """
        member = await self.member_repo.get_by_group_and_user(group.id, user_id)
        return max_role(
            member.role if member is not None else None,
            GroupRoleEnum.OWNER if group.is_owned_by_user(user_id) else None,
        )

    async def _reachable_group_ids(self, start: set[GroupId]) -> set[GroupId]:
        """沿参与关系 source → target 做正向可达闭包（viewer 的 participants 组集合）。"""
        visited = set(start)
        frontier = set(start)
        while frontier:
            relations = await self.relation_repo.get_by_sources(list(frontier))
            next_ids = {relation.target_group_id for relation in relations} - visited
            visited |= next_ids
            frontier = next_ids
        return visited

    async def _reverse_reachable_group_ids(self, start: set[GroupId]) -> set[GroupId]:
        """沿参与关系 target → source 做反向可达闭包（某组 participants 的来源组集合）。"""
        visited = set(start)
        frontier = set(start)
        while frontier:
            relations = await self.relation_repo.get_by_targets(list(frontier))
            next_ids = {relation.source_group_id for relation in relations} - visited
            visited |= next_ids
            frontier = next_ids
        return visited


class GroupOwnershipService:
    """owner 变更 / 解散的图规则（owner 图必须是 DAG）。"""

    def __init__(self, group_repo: GroupRepository,
                 member_repo: GroupMemberRepository):
        self.group_repo = group_repo
        self.member_repo = member_repo

    async def ensure_owner_exists(self, owner_kind: GroupOwnerKindEnum,
                                  owner_id: UUID) -> None:
        """group owner 目标必须存在且未删；user 由 iam 保证（不跨模块查）。"""
        if owner_kind is not GroupOwnerKindEnum.GROUP:
            return
        if await self.group_repo.get(GroupId(owner_id)) is None:
            raise GroupOwnerTargetNotFoundException('owner 目标 group 不存在或已删除')

    async def ensure_can_transfer_owner(self, group: Group,
                                        owner_kind: GroupOwnerKindEnum,
                                        owner_id: UUID) -> None:
        """转让 owner 前置：目标存在、用户是直接成员、owner 图不成环。"""
        if group.owner_kind is owner_kind and group.owner_id == owner_id:
            return
        await self.ensure_owner_exists(owner_kind, owner_id)
        if owner_kind is GroupOwnerKindEnum.USER:
            member = await self.member_repo.get_by_group_and_user(group.id, owner_id)
            if member is None:
                raise GroupOwnerTargetNotMemberException('转让 owner 的目标用户必须是该组直接成员')
            if member.role is GroupRoleEnum.GUEST:
                raise GroupOwnerTargetNotMemberException(
                    '转让 owner 的目标用户必须是 member 及以上')
            return
        await self._ensure_no_owner_cycle(group.id, GroupId(owner_id))

    async def ensure_dissolvable(self, group: Group) -> None:
        """解散前置：不能仍 owner 着其他组（必须先转让）。"""
        owned = await self.group_repo.get_owned_by_groups([group.id])
        if owned:
            raise GroupHasOwnedGroupsException('该组仍 owner 着其他组，请先转让')

    async def _ensure_no_owner_cycle(self, group_id: GroupId,
                                     new_owner_id: GroupId) -> None:
        """从新 owner 沿 owner 链向上走；遇到 group_id 即成环。"""
        cursor: GroupId | None = new_owner_id
        visited: set[GroupId] = set()
        while cursor is not None:
            if cursor == group_id:
                raise GroupOwnerCycleException('owner 图不能成环')
            if cursor in visited:
                raise GroupOwnerCycleException('owner 图已存在环，请先修复')
            visited.add(cursor)
            owner = await self.group_repo.get(cursor)
            if owner is None or owner.owner_kind is not GroupOwnerKindEnum.GROUP:
                return
            cursor = owner.owner_group_id
