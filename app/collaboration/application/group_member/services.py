"""组成员用例：列表 / 添加 / 改角色 / 移除 / 退出。"""
from typing import Any

from app.collaboration.application.common.decorators import (
    requires_permission,
    requires_session,
)
from app.collaboration.application.common.ports import AuditLogWriterPort
from app.collaboration.application.common.services import (
    GroupAccessService,
    GroupOwnerRefService,
    UserRefService,
)
from app.collaboration.application.group.exceptions import GroupOwnerMustTransferException
from app.collaboration.application.group_member.dto import (
    AddGroupMemberIn,
    ChangeGroupMemberRoleIn,
    GroupMemberListOut,
    GroupMemberOut,
)
from app.collaboration.application.group_member.exceptions import (
    GroupMemberAlreadyExistsException,
    GroupMemberIsOwnerException,
    GroupMemberNotFoundException,
)
from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.collaboration.domain.group_join_request.repositories import (
    GroupJoinRequestRepository,
)
from app.collaboration.domain.group_member.entities import GroupMember
from app.collaboration.domain.group_member.events import GroupMemberChanged
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.shared.enums import GroupRoleEnum
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import CurrentUser, UserId
from app.core.application.dto import RequestMeta
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType
from app.core.exceptions import UniqueConstraintException


class GroupMemberApplicationService:
    """组成员管理。添加 / 移除 member 是 manager+，任免 manager 是 owner。"""

    def __init__(self, *, in_transaction: InTransactionType,
                 member_repo: GroupMemberRepository,
                 join_request_repo: GroupJoinRequestRepository,
                 access: GroupAccessService,
                 event_bus: EventBus,
                 owner_refs: GroupOwnerRefService,
                 user_refs: UserRefService,
                 audit_log_writer: AuditLogWriterPort) -> None:
        self.in_transaction = in_transaction
        self.member_repo = member_repo
        self.join_request_repo = join_request_repo
        self.access = access
        self.event_bus = event_bus
        self.owner_refs = owner_refs
        self.user_refs = user_refs
        self.audit_log_writer = audit_log_writer

    @requires_permission('collaboration:group:read')
    async def get_members(self, group_id: GroupId,
                          current_user: CurrentUser) -> GroupMemberListOut:
        group = await self.access.load(group_id)
        await self.access.require(
            current_user, group.id, GroupCapabilityEnum.GROUP_VIEW)
        members = await self.member_repo.get_by_group_id(group.id)
        users = await self.user_refs.build(member.user_id for member in members)
        return GroupMemberListOut(
            group_id=group.id,
            owner=await self.owner_refs.build(group),
            members=[
                GroupMemberOut.from_domain(member, user=users.get(member.user_id))
                for member in members
            ],
        )

    @requires_permission('collaboration:group:admin_read')
    @requires_session
    async def get_admin_members(self, group_id: GroupId,
                                current_user: CurrentUser) -> GroupMemberListOut:
        """管理侧成员列表：不检查组能力；已解散组展示解散时的成员快照。"""
        group = await self.access.load_including_deleted(group_id)
        members = await self.member_repo.get_by_group_id(
            group.id, include_deleted=group.is_deleted)
        users = await self.user_refs.build(member.user_id for member in members)
        return GroupMemberListOut(
            group_id=group.id,
            owner=await self.owner_refs.build(group),
            members=[
                GroupMemberOut.from_domain(member, user=users.get(member.user_id))
                for member in members
            ],
        )

    @requires_permission('collaboration:group:read')
    async def add_member(self, group_id: GroupId, data: AddGroupMemberIn,
                         current_user: CurrentUser,
                         request_meta: RequestMeta | None = None) -> GroupMemberOut:
        role = data.role.as_group_role()
        async with self.in_transaction():
            group = await self.access.load(group_id)
            await self.access.require(
                current_user, group.id,
                GroupCapabilityEnum.GROUP_MANAGE_MANAGERS
                if role is GroupRoleEnum.MANAGER
                else GroupCapabilityEnum.GROUP_MANAGE_MEMBERS,
            )
            if group.is_owned_by_user(data.user_id):
                raise GroupMemberIsOwnerException('群主已隐式在组内，不能重复添加为成员')

            existing = await self.member_repo.get_by_group_and_user(
                group.id, data.user_id, include_deleted=True)
            if existing is not None and not existing.is_deleted:
                raise GroupMemberAlreadyExistsException('该用户已是组成员')
            if existing is not None:
                existing.activate(role, current_user.user_id)
                member = await self.member_repo.update(existing)
            else:
                try:
                    member = await self.member_repo.create(GroupMember.create(
                        group_id=group.id,
                        user_id=data.user_id,
                        role=role,
                        created_by=current_user.user_id,
                    ))
                except UniqueConstraintException as exc:
                    raise GroupMemberAlreadyExistsException('该用户已是组成员') from exc
            await self.event_bus.publish(GroupMemberChanged(
                group_id=group.id.value, user_id=member.user_id))
            # 被直接添加为成员：该用户在本组的待审批入组申请自动失效
            pendings = await self.join_request_repo.get_by_group_and_user(
                group.id, data.user_id, status=GroupJoinRequestStatusEnum.PENDING)
            for pending in pendings:
                pending.invalidate('用户已是组成员', current_user.user_id)
                await self.join_request_repo.update(pending)
            await self._audit(
                group, member, 'add', current_user, request_meta,
                detail={'role': role.value})
        users = await self.user_refs.build([member.user_id])
        return GroupMemberOut.from_domain(member, user=users.get(member.user_id))

    @requires_permission('collaboration:group:read')
    async def change_member_role(self, group_id: GroupId,
                                 data: ChangeGroupMemberRoleIn,
                                 current_user: CurrentUser,
                                 request_meta: RequestMeta | None = None) -> GroupMemberOut:
        role = data.role.as_group_role()
        async with self.in_transaction():
            group = await self.access.load(group_id)
            if group.is_owned_by_user(data.user_id):
                raise GroupMemberIsOwnerException('群主的角色不能通过成员变更修改')
            member = await self.member_repo.get_by_group_and_user(group.id, data.user_id)
            if member is None:
                raise GroupMemberNotFoundException('成员不存在')

            # 涉及 manager 的任免是 owner 权限；member ↔ guest 只需 manager+
            involves_manager = (role is GroupRoleEnum.MANAGER
                                or member.role is GroupRoleEnum.MANAGER)
            await self.access.require(
                current_user, group.id,
                GroupCapabilityEnum.GROUP_MANAGE_MANAGERS
                if involves_manager
                else GroupCapabilityEnum.GROUP_MANAGE_MEMBERS,
            )
            if member.role is not role:
                before = member.role
                member.change_role(role, current_user.user_id)
                await self.member_repo.update(member)
                await self.event_bus.publish(GroupMemberChanged(
                group_id=group.id.value, user_id=member.user_id))
                await self._audit(
                    group, member, 'change_role', current_user, request_meta,
                    detail={'before': before.value, 'after': role.value})
        users = await self.user_refs.build([member.user_id])
        return GroupMemberOut.from_domain(member, user=users.get(member.user_id))

    @requires_permission('collaboration:group:read')
    async def remove_member(self, group_id: GroupId, user_id: UserId,
                            current_user: CurrentUser,
                            request_meta: RequestMeta | None = None) -> None:
        async with self.in_transaction():
            group = await self.access.load(group_id)
            if group.is_owned_by_user(user_id):
                raise GroupMemberIsOwnerException('群主不能被移除，请先转让群主')
            member = await self.member_repo.get_by_group_and_user(group.id, user_id)
            if member is None:
                raise GroupMemberNotFoundException('成员不存在')
            await self.access.require(
                current_user, group.id,
                GroupCapabilityEnum.GROUP_MANAGE_MANAGERS
                if member.role is GroupRoleEnum.MANAGER
                else GroupCapabilityEnum.GROUP_MANAGE_MEMBERS,
            )
            before = member.role
            member.delete(current_user.user_id)
            await self.member_repo.update(member)
            await self.event_bus.publish(GroupMemberChanged(
                group_id=group.id.value, user_id=member.user_id))
            await self._audit(
                group, member, 'remove', current_user,
                request_meta, detail={'role': before.value})

    @requires_permission('collaboration:group:read')
    async def leave_group(self, group_id: GroupId, current_user: CurrentUser,
                          request_meta: RequestMeta | None = None) -> None:
        async with self.in_transaction():
            group = await self.access.load(group_id)
            if group.is_owned_by_user(current_user.user_id):
                raise GroupOwnerMustTransferException('群主需先转让才能退出组')
            member = await self.member_repo.get_by_group_and_user(
                group.id, current_user.user_id)
            if member is None:
                # 通过 owner 组 / 参与关系获得角色的派生成员没有直接成员行，不能直接退出
                raise GroupMemberNotFoundException('你不在该组中')
            await self.access.require(
                current_user, group.id, GroupCapabilityEnum.GROUP_LEAVE)
            before = member.role
            member.delete(current_user.user_id)
            await self.member_repo.update(member)
            await self.event_bus.publish(GroupMemberChanged(
                group_id=group.id.value, user_id=member.user_id))
            await self._audit(
                group, member, 'leave', current_user,
                request_meta, detail={'role': before.value})

    async def _audit(self, group: Group, member: GroupMember, action: str,
                     current_user: CurrentUser, request_meta: RequestMeta | None,
                     detail: dict[str, Any] | None = None) -> None:
        users = await self.user_refs.build([member.user_id])
        ref = users.get(member.user_id)
        member_name = (ref.nickname or ref.username) if ref else None
        label = member_name or str(member.user_id)
        summary = {
            'add': f'添加组成员 {label}',
            'change_role': f'调整组成员角色 {label}',
            'remove': f'移除组成员 {label}',
            'leave': f'退出协作组 {group.name}',
        }[action]
        await self.audit_log_writer.write(
            resource='group_member',
            action=action,
            summary=summary,
            current_user=current_user,
            request_meta=request_meta,
            target_type='group_member',
            target_id=str(member.id.value),
            target_name=label,
            detail={
                'group_id': str(group.id.value),
                'user_id': str(member.user_id),
                **(detail or {}),
            },
        )
