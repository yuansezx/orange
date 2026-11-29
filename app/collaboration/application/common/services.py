"""应用层共用服务：用户 / 组引用装配、组内 capability 判定。

- `UserRefService` / `GroupRefService` / `GroupOwnerRefService`：批量解析展示引用，避免 N+1；
- `GroupAccessService`：加载组 + 组内 capability 判定（超管旁路）；功能权限仍由装饰器负责。
"""
from collections.abc import Iterable, Sequence
from uuid import UUID

from loguru import logger

from app.collaboration.application.common.dto import (
    CurrentUser,
    GroupOwnerOut,
    GroupRefOut,
    UserRefOut,
)
from app.collaboration.application.common.enums import UserTypeEnum
from app.collaboration.application.common.exceptions import (
    CollaborationPermissionDeniedException,
)
from app.collaboration.application.common.ports import UserDirectoryPort
from app.collaboration.application.group.exceptions import GroupNotFoundException
from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.repositories import GroupRepository
from app.collaboration.domain.group.services import GroupPermissionService
from app.collaboration.domain.shared.enums import GroupOwnerKindEnum
from app.collaboration.domain.shared.value_objects import GroupId, GroupScope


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
    """组加载 + 组内 capability 判定（超管完全豁免）。"""

    def __init__(self, group_repo: GroupRepository):
        self.group_repo = group_repo

    async def load(self, group_id: GroupId) -> Group:
        group = await self.group_repo.get(group_id)
        if group is None:
            raise GroupNotFoundException('组不存在或已解散')
        return group

    @staticmethod
    def can(scope: GroupScope, group_id: GroupId, capability: GroupCapabilityEnum,
            *, current_user: CurrentUser | None = None) -> bool:
        if current_user is not None and current_user.user_type is UserTypeEnum.SUPER_ADMIN:
            return True
        return GroupPermissionService.can(scope.get_role(group_id), capability)

    @classmethod
    def require(cls, scope: GroupScope, group_id: GroupId,
                capability: GroupCapabilityEnum,
                *, current_user: CurrentUser | None = None) -> None:
        if not cls.can(scope, group_id, capability, current_user=current_user):
            raise CollaborationPermissionDeniedException('组内权限不足')

    @classmethod
    def require_any(cls, scope: GroupScope, group_ids: Sequence[GroupId],
                    capability: GroupCapabilityEnum,
                    *, current_user: CurrentUser | None = None) -> None:
        if not any(cls.can(scope, group_id, capability, current_user=current_user)
                   for group_id in group_ids):
            raise CollaborationPermissionDeniedException('组内权限不足')
