"""应用层共用服务：用户 / 组引用装配、组内能力判定。

- `UserRefService` / `GroupRefService` / `GroupOwnerRefService`：批量解析展示引用，避免 N+1；
- `GroupAccessService`：加载组 + 经 ReBAC 引擎判定组内能力（超管旁路）。
"""
from collections.abc import Iterable, Sequence
from uuid import UUID

from loguru import logger

from app.collaboration.application.common.dto import (
    AuthContext,
    CurrentUser,
    GroupOwnerOut,
    GroupRefOut,
    OperatorIn,
    UserRefOut,
)
from app.collaboration.application.common.enums import UserTypeEnum
from app.collaboration.application.common.exceptions import (
    CollaborationPermissionDeniedException,
)
from app.collaboration.application.common.ports import GroupAuthzPort, UserDirectoryPort
from app.collaboration.application.group.exceptions import GroupNotFoundException
from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.repositories import GroupRepository
from app.collaboration.domain.shared.enums import GroupOwnerKindEnum, GroupRoleEnum
from app.collaboration.domain.shared.value_objects import GroupId


class UserRefService:
    """批量用户展示引用；目录失败时降级为不含引用信息。"""

    def __init__(self, directory: UserDirectoryPort):
        self.directory = directory

    async def build(self, user_ids: Iterable[UUID]) -> dict[UUID, UserRefOut]:
        ids = list(set(user_ids))
        if not ids:
            return {}
        try:
            users = await self.directory.get_users(ids)
        except Exception:
            logger.exception('解析用户展示信息失败，降级为不含引用信息')
            return {}
        return {user.id: user for user in users}


class OperatorContextService:
    """模块经 Python API 调用时，把裸操作人上下文补成 `CurrentUser`（审计 / 超管旁路用）。"""

    def __init__(self, user_refs: UserRefService) -> None:
        self.user_refs = user_refs

    async def build(self, operator: OperatorIn) -> CurrentUser:
        refs = await self.user_refs.build([operator.user_id])
        ref = refs.get(operator.user_id)
        auth = (AuthContext(method=operator.auth_method,
                            api_key_id=operator.api_key_id)
                if operator.auth_method is not None else None)
        return CurrentUser(
            user_id=operator.user_id,
            username=ref.username if ref else '',
            nickname=ref.nickname if ref else '',
            user_type=(UserTypeEnum.SUPER_ADMIN if operator.is_super_admin
                       else UserTypeEnum.ADMIN_CREATED),
            auth=auth,
        )


class GroupRefService:
    """批量组引用（关系列表展示用；含已删组，避免历史显示空白）。"""

    def __init__(self, group_repo: GroupRepository):
        self.group_repo = group_repo

    async def build(self, group_ids: Iterable[GroupId]) -> dict[GroupId, GroupRefOut]:
        ids = list(set(group_ids))
        if not ids:
            return {}
        groups = await self.group_repo.get_by_ids(ids, include_deleted=True)
        return {group.id: GroupRefOut(id=group.id, name=group.name) for group in groups}


class GroupOwnerRefService:
    """组 owner 展示引用：user → 昵称；group → 组名。"""

    def __init__(self, group_repo: GroupRepository, user_refs: UserRefService):
        self.group_repo = group_repo
        self.user_refs = user_refs

    async def build(self, group: Group) -> GroupOwnerOut:
        return (await self.build_many([group]))[group.id]

    async def build_many(self, groups: Sequence[Group]) -> dict[GroupId, GroupOwnerOut]:
        user_ids = {
            group.owner_id for group in groups
            if group.owner_kind is GroupOwnerKindEnum.USER
        }
        owner_group_ids = {
            GroupId(group.owner_id) for group in groups
            if group.owner_kind is GroupOwnerKindEnum.GROUP
        }
        user_map = await self.user_refs.build(user_ids)
        owner_groups = {
            group.id: group
            for group in await self.group_repo.get_by_ids(list(owner_group_ids))
        } if owner_group_ids else {}

        result: dict[GroupId, GroupOwnerOut] = {}
        for group in groups:
            if group.owner_kind is GroupOwnerKindEnum.USER:
                ref = user_map.get(group.owner_id)
                result[group.id] = GroupOwnerOut(
                    kind=GroupOwnerKindEnum.USER,
                    id=group.owner_id,
                    name=(ref.nickname or ref.username) if ref else None,
                )
            else:
                owner = owner_groups.get(GroupId(group.owner_id))
                result[group.id] = GroupOwnerOut(
                    kind=GroupOwnerKindEnum.GROUP,
                    id=group.owner_id,
                    name=owner.name if owner else None,
                )
        return result


class GroupAccessService:
    """组加载 + 组内能力判定。

    判定全部交给 `GroupAuthzPort`（引擎）；超管在应用层旁路，不改写引擎关系。
    `my_role` 只是展示值，不影响判定。
    """

    def __init__(self, group_repo: GroupRepository, authz: GroupAuthzPort):
        self.group_repo = group_repo
        self.authz = authz

    async def load(self, group_id: GroupId) -> Group:
        group = await self.group_repo.get(group_id)
        if group is None:
            raise GroupNotFoundException('组不存在或已解散')
        return group

    async def list_group_ids(self, user_id: UUID,
                             capability: GroupCapabilityEnum) -> set[UUID]:
        """用户具备某能力的组（列表可见范围）。"""
        return await self.authz.list_group_ids(user_id, capability)

    async def resolve_role(self, current_user: CurrentUser,
                           group_id: GroupId) -> GroupRoleEnum | None:
        if self._is_super_admin(current_user):
            # 超管具备全部能力；展示上按 owner 呈现，便于前端显示管理入口
            return GroupRoleEnum.OWNER
        return await self.authz.resolve_role(current_user.user_id, group_id.value)

    async def resolve_roles(self, user_id: UUID) -> dict[GroupId, GroupRoleEnum]:
        """用户的全部有效角色（4 次 LookupResources；最强角色优先）。"""
        roles: dict[GroupId, GroupRoleEnum] = {}
        for role in (GroupRoleEnum.OWNER, GroupRoleEnum.MANAGER,
                     GroupRoleEnum.MEMBER, GroupRoleEnum.GUEST):
            for group_id in await self.authz.list_group_ids_by_role(user_id, role):
                roles.setdefault(GroupId(group_id), role)
        return roles

    async def resolve_roles_for_groups(
            self, user_id: UUID,
            group_ids: Sequence[GroupId]) -> dict[GroupId, GroupRoleEnum]:
        roles = await self.resolve_roles(user_id)
        return {group_id: roles[group_id] for group_id in group_ids
                if group_id in roles}

    async def can(self, current_user: CurrentUser, group_id: GroupId,
                  capability: GroupCapabilityEnum) -> bool:
        if self._is_super_admin(current_user):
            return True
        return await self.authz.can(
            current_user.user_id, group_id.value, capability)

    async def require(self, current_user: CurrentUser, group_id: GroupId,
                      capability: GroupCapabilityEnum) -> None:
        if not await self.can(current_user, group_id, capability):
            raise CollaborationPermissionDeniedException('组内权限不足')

    async def require_any(self, current_user: CurrentUser,
                          group_ids: Sequence[GroupId],
                          capability: GroupCapabilityEnum) -> None:
        for group_id in group_ids:
            if await self.can(current_user, group_id, capability):
                return
        raise CollaborationPermissionDeniedException('组内权限不足')

    @staticmethod
    def _is_super_admin(current_user: CurrentUser) -> bool:
        return current_user.user_type is UserTypeEnum.SUPER_ADMIN
