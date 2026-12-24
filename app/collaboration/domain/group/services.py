"""group 的 owner 图规则（授权判定已全部交给 ReBAC 引擎）。"""
from uuid import UUID

from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.exceptions import (
    GroupHasOwnedGroupsException,
    GroupOwnerCycleException,
    GroupOwnerTargetNotFoundException,
    GroupOwnerTargetNotMemberException,
)
from app.collaboration.domain.group.repositories import GroupRepository
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.shared.enums import GroupOwnerKindEnum, GroupRoleEnum
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import UserId


class GroupOwnershipService:
    """owner 变更 / 解散的图规则（owner 图必须是 DAG）。

    这里只做 DB 事实校验；角色与能力推导由引擎完成。
    """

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
            raise GroupOwnerTargetNotFoundException('群主目标组不存在或已删除')

    async def ensure_can_transfer_owner(self, group: Group,
                                        owner_kind: GroupOwnerKindEnum,
                                        owner_id: UUID) -> None:
        """转让 owner 前置：目标存在、用户是直接成员、owner 图不成环。"""
        if group.owner_kind is owner_kind and group.owner_id == owner_id:
            return
        await self.ensure_owner_exists(owner_kind, owner_id)
        if owner_kind is GroupOwnerKindEnum.USER:
            member = await self.member_repo.get_by_group_and_user(
                group.id, UserId(owner_id))
            if member is None:
                raise GroupOwnerTargetNotMemberException('转让群主的目标用户必须是该组直接成员')
            if member.role is GroupRoleEnum.GUEST:
                raise GroupOwnerTargetNotMemberException(
                    '转让群主的目标用户必须是成员及以上')
            return
        await self._ensure_no_owner_cycle(group.id, GroupId(owner_id))

    async def ensure_dissolvable(self, group: Group) -> None:
        """解散前置：不能仍 owner 着其他组（必须先转让）。"""
        owned = await self.group_repo.get_owned_by_groups([group.id])
        if owned:
            raise GroupHasOwnedGroupsException('该组仍是其他组的群主，请先转让')

    async def _ensure_no_owner_cycle(self, group_id: GroupId,
                                     new_owner_id: GroupId) -> None:
        """从新 owner 沿 owner 链向上走；遇到 group_id 即成环。"""
        cursor: GroupId | None = new_owner_id
        visited: set[GroupId] = set()
        while cursor is not None:
            if cursor == group_id:
                raise GroupOwnerCycleException('群主归属不能成环')
            if cursor in visited:
                raise GroupOwnerCycleException('群主归属已存在环，请先修复')
            visited.add(cursor)
            owner = await self.group_repo.get(cursor)
            if owner is None or owner.owner_kind is not GroupOwnerKindEnum.GROUP:
                return
            cursor = owner.owner_group_id
