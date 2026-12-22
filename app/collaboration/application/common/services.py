"""应用层共用服务：用户 / 组引用装配、组内能力判定。

- `UserRefService` / `GroupRefService` / `GroupOwnerRefService`：批量解析展示引用，避免 N+1；
- `GroupAccessService`：加载组 + 经 ReBAC 引擎判定组内能力（超管旁路）。
"""
from collections.abc import Iterable, Sequence
from uuid import UUID

from loguru import logger

from app.collaboration.application.common.dto import (
    GroupOwnerOut,
    GroupPublicRefOut,
    GroupRefOut,
    GroupRoleOut,
    GroupScopeOut,
    OperatorIn,
    UserRefOut,
)
from app.collaboration.application.common.exceptions import (
    CollaborationPermissionDeniedException,
    CollaborationSuperAdminNotFoundException,
)
from app.collaboration.application.common.ports import GroupAuthzPort, UserDirectoryPort
from app.collaboration.application.group.exceptions import GroupNotFoundException
from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.events import GroupOwnerChanged
from app.collaboration.domain.group.repositories import GroupRepository
from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.collaboration.domain.group_join_request.repositories import (
    GroupJoinRequestRepository,
)
from app.collaboration.domain.group_member.events import GroupMemberChanged
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.group_resource.enums import ResourcePermissionEnum
from app.collaboration.domain.group_resource_share.events import (
    GroupResourceShareChanged,
)
from app.collaboration.domain.group_resource_share.repositories import (
    GroupResourceShareRepository,
)
from app.collaboration.domain.shared.enums import GroupOwnerKindEnum, GroupRoleEnum
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import (
    AuthContext,
    CurrentUser,
    DataScopeSpec,
    UserId,
    UserTypeEnum,
)
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType


class UserRefService:
    """批量用户展示引用；目录失败时降级为不含引用信息。"""

    def __init__(self, directory: UserDirectoryPort):
        self.directory = directory

    async def build(self, user_ids: Iterable[UserId]) -> dict[UserId, UserRefOut]:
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
    """模块经 Python API 调用时，把裸操作人上下文补成 `CurrentUser`（审计 / 归属用）。"""

    def __init__(self, user_refs: UserRefService) -> None:
        self.user_refs = user_refs

    async def build(self, operator: OperatorIn) -> CurrentUser:
        user_id = operator.user_id
        refs = await self.user_refs.build([user_id])
        ref = refs.get(user_id)
        auth = (
            AuthContext(
                method=operator.auth_method,
                api_key_id=operator.api_key_id,
            ) if operator.auth_method is not None else None
        )
        return CurrentUser(
            user_id=user_id,
            username=ref.username if ref else '',
            nickname=ref.nickname if ref else '',
            user_type=UserTypeEnum.ADMIN_CREATED,
            # Python API 调用方上下文不涉及 iam 数据范围；占位满足快照契约
            data_scope_spec=DataScopeSpec.own(user_id),
            dept=None,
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

    async def get_refs(self, group_ids: Iterable[GroupId]) -> list[GroupPublicRefOut]:
        """公开引用（含已删组，保留顺序由调用方处理）。"""
        ids = list(group_ids)
        if not ids:
            return []
        groups = await self.group_repo.get_by_ids(ids, include_deleted=True)
        return [
            GroupPublicRefOut(
                id=group.id,
                name=group.name,
                status=group.status,
                deleted=group.is_deleted,
            )
            for group in groups
        ]


class GroupOwnerRefService:
    """组 owner 展示引用：user → 昵称；group → 组名。"""

    def __init__(self, group_repo: GroupRepository, user_refs: UserRefService):
        self.group_repo = group_repo
        self.user_refs = user_refs

    async def build(self, group: Group) -> GroupOwnerOut:
        return (await self.build_many([group]))[group.id]

    async def build_many(self, groups: Sequence[Group]) -> dict[GroupId, GroupOwnerOut]:
        user_ids = {
            UserId(group.owner_id) for group in groups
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
                ref = user_map.get(UserId(group.owner_id))
                result[group.id] = GroupOwnerOut(
                    kind=GroupOwnerKindEnum.USER,
                    id=group.owner_id,
                    name=(ref.nickname or ref.username) if ref else None,
                    avatar_url=ref.avatar_url if ref else None,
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

    判定全部交给 `GroupAuthzPort`（引擎），只返回引擎事实；用户侧不做超管旁路
    （超管旁路归入口功能码 / 管理侧）。`my_role` 只是展示值，不影响判定。
    """

    def __init__(self, group_repo: GroupRepository, authz: GroupAuthzPort):
        self.group_repo = group_repo
        self.authz = authz

    async def load(self, group_id: GroupId) -> Group:
        group = await self.group_repo.get(group_id)
        if group is None:
            raise GroupNotFoundException('组不存在或已解散')
        return group

    async def load_including_deleted(self, group_id: GroupId) -> Group:
        """管理侧读：组已解散也返回（成员 / 资源汇总按已删事实展示）。"""
        group = await self.group_repo.get(group_id, include_deleted=True)
        if group is None:
            raise GroupNotFoundException('组不存在')
        return group

    async def list_group_ids(self, user_id: UserId,
                             capability: GroupCapabilityEnum) -> set[GroupId]:
        """用户具备某能力的组（列表可见范围）。"""
        return await self.authz.list_group_ids(user_id, capability)

    async def resolve_role(self, current_user: CurrentUser,
                           group_id: GroupId) -> GroupRoleEnum | None:
        return await self.resolve_role_for_user(current_user.user_id, group_id)

    async def resolve_role_for_user(self, user_id: UserId,
                                    group_id: GroupId) -> GroupRoleEnum | None:
        """裸 user_id 的单组有效角色（纯引擎事实）。"""
        return await self.authz.resolve_role(user_id, group_id)

    async def resolve_roles(self, user_id: UserId) -> dict[GroupId, GroupRoleEnum]:
        """用户的全部有效角色（4 次 LookupResources；最强角色优先）。"""
        roles: dict[GroupId, GroupRoleEnum] = {}
        for role in (GroupRoleEnum.OWNER, GroupRoleEnum.MANAGER,
                     GroupRoleEnum.MEMBER, GroupRoleEnum.GUEST):
            for group_id in await self.authz.list_group_ids_by_role(user_id, role):
                roles.setdefault(group_id, role)
        return roles

    async def resolve_roles_for_groups(
            self, user_id: UserId,
            group_ids: Sequence[GroupId]) -> dict[GroupId, GroupRoleEnum]:
        roles = await self.resolve_roles(user_id)
        return {group_id: roles[group_id] for group_id in group_ids
                if group_id in roles}

    async def resolve_scope(self, user_id: UserId) -> GroupScopeOut:
        """用户的协作组范围（直接组 + 有效 / 治理 / 参与者组 + 有效角色）。"""
        roles = await self.resolve_roles(user_id)
        direct_ids = await self.authz.list_direct_group_ids(user_id)
        effective_ids = frozenset(roles)
        governance_ids = frozenset(
            group_id for group_id, role in roles.items()
            if role in (GroupRoleEnum.OWNER, GroupRoleEnum.MANAGER))
        return GroupScopeOut(
            user_id=user_id,
            direct_group_ids=frozenset(direct_ids),
            effective_group_ids=effective_ids,
            governance_group_ids=governance_ids,
            participant_group_ids=effective_ids,
            roles=[
                GroupRoleOut(group_id=group_id, role=role)
                for group_id, role in roles.items()
            ],
        )

    async def can_capability(self, user_id: UserId, group_id: GroupId,
                             capability: GroupCapabilityEnum) -> bool:
        """裸 user_id 的组能力判定（纯引擎事实）。"""
        return await self.authz.can(user_id, group_id, capability)

    async def can_resource(self, user_id: UserId, *, module_code: str,
                           resource_type: str, resource_id: UUID,
                           permission: ResourcePermissionEnum) -> bool:
        return await self.authz.can_resource(
            user_id,
            module_code=module_code,
            resource_type=resource_type,
            resource_id=resource_id,
            permission=permission,
        )

    async def list_allowed_resources(
            self, user_id: UserId, *, module_code: str, resource_type: str,
            permission: ResourcePermissionEnum) -> set[UUID]:
        return await self.authz.list_allowed_resources(
            user_id,
            module_code=module_code,
            resource_type=resource_type,
            permission=permission,
        )

    async def participants(self, group_id: GroupId) -> set[UserId]:
        return await self.authz.participants(group_id)

    async def can(self, current_user: CurrentUser, group_id: GroupId,
                  capability: GroupCapabilityEnum) -> bool:
        return await self.can_capability(
            current_user.user_id, group_id, capability)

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


class UserCleanupService:
    """用户被彻底删除后的协作数据清理（系统路径，无操作人权限校验）。

    触发：iam 的 `UserHardDeleted`（at-least-once，回调须幂等）。
    - 该用户名下的组：owner 转给组内 manager；没有则转给平台超管（已解散组同样处理）；
    - 该用户的直接成员行：软删；
    - 共享给该用户的资源行：撤销；
    - 引擎中以该用户为 subject 的边（含资源 creator）：整体 purge。

    软删用户不触发清理：可恢复，owner 引用仍然有效；只有物理删除才会留下悬空 id。
    审计字段的 `deleted_by` / `updated_by` 记发事件的管理员。
    """

    def __init__(self, *, in_transaction: InTransactionType,
                 group_repo: GroupRepository,
                 member_repo: GroupMemberRepository,
                 join_request_repo: GroupJoinRequestRepository,
                 share_repo: GroupResourceShareRepository,
                 authz: GroupAuthzPort,
                 event_bus: EventBus,
                 user_directory: UserDirectoryPort) -> None:
        self.in_transaction = in_transaction
        self.group_repo = group_repo
        self.member_repo = member_repo
        self.join_request_repo = join_request_repo
        self.share_repo = share_repo
        self.authz = authz
        self.event_bus = event_bus
        self.user_directory = user_directory

    async def cleanup(self, user_id: UserId, operator_id: UserId) -> None:
        async with self.in_transaction():
            await self._transfer_owned_groups(user_id, operator_id)
            await self._remove_memberships(user_id, operator_id)
            await self._invalidate_join_requests(user_id, operator_id)
            await self._revoke_shares(user_id, operator_id)

        # DB 事实已提交；引擎兜底 purge（没有投影事件覆盖的 creator 边也在这里移除）。
        # 失败向上抛给 relay，按 at-least-once 重试；上面的清理步骤本身幂等。
        await self.authz.delete_user(user_id)
        logger.info('用户 {} 已彻底删除，协作数据清理完成（操作人 {}）',
                    user_id, operator_id)

    async def _transfer_owned_groups(self, user_id: UserId,
                                     operator_id: UserId) -> None:
        groups = await self.group_repo.get_owned_by_user(
            user_id, include_deleted=True)
        if not groups:
            return
        replacements = await self._resolve_manager_replacements(groups)

        admin_id: UserId | None = None
        for group in groups:
            replacement = replacements.get(group.id)
            if replacement is None:
                if admin_id is None:
                    admin_id = await self.user_directory.get_super_admin_id()
                    if admin_id is None:
                        raise CollaborationSuperAdminNotFoundException(
                            '平台超管不存在，无法接管无人可接的协作组')
                replacement = admin_id
            group.reassign_owner(
                GroupOwnerKindEnum.USER, replacement.value, operator_id)
            await self.group_repo.update(group)
            await self.event_bus.publish(
                GroupOwnerChanged(group_id=group.id.value))
            logger.info('协作组 {} 的群主由已删除用户 {} 转给 {}',
                        group.id.value, user_id, replacement)

    async def _resolve_manager_replacements(
            self, groups: Sequence[Group]) -> dict[GroupId, UserId]:
        """每个组的首选接管人：最早加入、且仍然存在的 manager。

        批量硬删时同批另一个 manager 可能也已被物理删除，故用目录批量确认仍在。
        已解散组不取成员（成员行随解散软删），直接走超管兜底。
        """
        candidates: dict[GroupId, list[UserId]] = {}
        for group in groups:
            if group.is_deleted:
                continue
            members = await self.member_repo.get_by_group_id(group.id)
            managers = sorted(
                (member for member in members
                 if member.role is GroupRoleEnum.MANAGER),
                key=lambda member: (member.created_at, member.id.value))
            if managers:
                candidates[group.id] = [member.user_id for member in managers]
        if not candidates:
            return {}

        user_ids = {user_id for ids in candidates.values() for user_id in ids}
        existing = {ref.id for ref in
                    await self.user_directory.get_users(list(user_ids))}
        replacements: dict[GroupId, UserId] = {}
        for group_id, ids in candidates.items():
            for user_id in ids:
                if user_id in existing:
                    replacements[group_id] = user_id
                    break
        return replacements

    async def _remove_memberships(self, user_id: UserId,
                                  operator_id: UserId) -> None:
        members = await self.member_repo.get_by_user_id(user_id)
        for member in members:
            member.delete(operator_id)
            await self.member_repo.update(member)
            await self.event_bus.publish(GroupMemberChanged(
                group_id=member.group_id.value, user_id=user_id))

    async def _invalidate_join_requests(self, user_id: UserId,
                                        operator_id: UserId) -> None:
        """用户被彻底删除：其待审批入组申请自动失效（防止审批后写入悬空成员）。"""
        pendings = await self.join_request_repo.get_by_user(
            user_id, status=GroupJoinRequestStatusEnum.PENDING)
        for request in pendings:
            request.invalidate('用户已删除', operator_id)
            await self.join_request_repo.update(request)

    async def _revoke_shares(self, user_id: UserId, operator_id: UserId) -> None:
        shares = await self.share_repo.get_by_target_user(user_id)
        resources: dict[tuple[str, str, UUID], None] = {}
        for share in shares:
            share.revoke(operator_id)
            await self.share_repo.update(share)
            resources[(share.module_code, share.resource_type,
                       share.resource_id)] = None
        for module_code, resource_type, resource_id in resources:
            await self.event_bus.publish(GroupResourceShareChanged(
                module_code=module_code,
                resource_type=resource_type,
                resource_id=resource_id,
            ))
