"""组用例：建组 / 查询 / 改名 / 归档 / 转让 / 解散 / 恢复 / 彻底删除。"""
from typing import Any

from loguru import logger

from app.collaboration.application.common.decorators import (
    requires_permission,
    requires_session,
)
from app.collaboration.application.common.dto import GroupOwnerOut
from app.collaboration.application.common.ports import AuditLogWriterPort
from app.collaboration.application.common.services import (
    GroupAccessService,
    GroupOwnerRefService,
)
from app.collaboration.application.group.dto import (
    CreateGroupIn,
    GetAdminGroupsIn,
    GetGroupsIn,
    GroupOut,
    TransferGroupOwnerIn,
    UpdateGroupAccessPolicyIn,
    UpdateGroupIn,
)
from app.collaboration.application.group.exceptions import (
    GroupNotDeletedException,
    GroupNotFoundException,
)
from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.events import (
    GroupDissolved,
    GroupHardDeleted,
    GroupOwnerChanged,
    GroupRestored,
)
from app.collaboration.domain.group.exceptions import (
    GroupHasOwnedGroupsException,
    GroupOwnerTargetNotFoundException,
    InvalidGroupNameException,
)
from app.collaboration.domain.group.repositories import GroupRepository, SearchGroup
from app.collaboration.domain.group.services import GroupOwnershipService
from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.collaboration.domain.group_join_request.repositories import (
    GroupJoinRequestRepository,
)
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.group_relation.repositories import GroupRelationRepository
from app.collaboration.domain.group_relation_request.repositories import (
    GroupRelationRequestRepository,
)
from app.collaboration.domain.group_resource.events import GroupResourceRemoved
from app.collaboration.domain.group_resource.repositories import (
    GroupResourceRepository,
)
from app.collaboration.domain.group_resource_share.repositories import (
    GroupResourceShareRepository,
)
from app.collaboration.domain.group_resource_transfer.enums import (
    GroupResourceTransferStatusEnum,
)
from app.collaboration.domain.group_resource_transfer.repositories import (
    GroupResourceTransferRepository,
)
from app.collaboration.domain.shared.enums import (
    GroupJoinModeEnum,
    GroupOwnerKindEnum,
    GroupRoleEnum,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import CurrentUser
from app.core.application.dto import RequestMeta
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType
from app.core.exceptions import BusinessBaseException
from app.core.utils.schemas import PageResult


class GroupApplicationService:
    """组用例。组内 capability 由引擎判定（`GroupAccessService`），超管旁路。"""

    def __init__(self, *, in_transaction: InTransactionType,
                 group_repo: GroupRepository,
                 member_repo: GroupMemberRepository,
                 join_request_repo: GroupJoinRequestRepository,
                 relation_repo: GroupRelationRepository,
                 request_repo: GroupRelationRequestRepository,
                 transfer_repo: GroupResourceTransferRepository,
                 resource_repo: GroupResourceRepository,
                 share_repo: GroupResourceShareRepository,
                 ownership_service: GroupOwnershipService,
                 access: GroupAccessService,
                 owner_refs: GroupOwnerRefService,
                 audit_log_writer: AuditLogWriterPort,
                 event_bus: EventBus) -> None:
        self.in_transaction = in_transaction
        self.group_repo = group_repo
        self.member_repo = member_repo
        self.join_request_repo = join_request_repo
        self.relation_repo = relation_repo
        self.request_repo = request_repo
        self.transfer_repo = transfer_repo
        self.resource_repo = resource_repo
        self.share_repo = share_repo
        self.ownership_service = ownership_service
        self.access = access
        self.owner_refs = owner_refs
        self.audit_log_writer = audit_log_writer
        self.event_bus = event_bus

    # ---------------- 读 ----------------

    @requires_permission('collaboration:group:read')
    async def get_groups(self, data: GetGroupsIn,
                         current_user: CurrentUser) -> PageResult[GroupOut]:
        """我可见的组（引擎 `group_view`，含归档、不含已解散）。"""
        visible_ids = await self.access.list_group_ids(
            current_user.user_id, GroupCapabilityEnum.GROUP_VIEW)
        search = SearchGroup(
            keyword=data.keyword,
            status=data.status,
            group_ids=frozenset(visible_ids),
            sort_by=data.sort_by,
            order=data.order,
        )
        result = await self.group_repo.search(search, data.page_size, data.page)
        groups = result.data or []
        owners = await self.owner_refs.build_many(groups)
        roles = await self.access.resolve_roles_for_groups(
            current_user.user_id, [group.id for group in groups])
        return PageResult(
            page=result.page,
            page_size=result.page_size,
            total=result.total,
            data=[
                GroupOut.from_domain(
                    group, owner=owners[group.id], my_role=roles.get(group.id))
                for group in groups
            ],
        )

    @requires_permission('collaboration:group:read')
    async def get_group(self, group_id: GroupId,
                        current_user: CurrentUser) -> GroupOut:
        group = await self.access.load(group_id)
        await self.access.require(
            current_user, group.id, GroupCapabilityEnum.GROUP_VIEW)
        return GroupOut.from_domain(
            group,
            owner=await self.owner_refs.build(group),
            my_role=await self.access.resolve_role(current_user, group.id),
        )

    # ---------------- 管理侧读（含回收站） ----------------

    @requires_permission('collaboration:group:admin_read')
    @requires_session
    async def get_admin_groups(self, data: GetAdminGroupsIn,
                               current_user: CurrentUser) -> PageResult[GroupOut]:
        """管理侧组列表：不限可见范围；`deleted=True` 只看回收站。"""
        result = await self.group_repo.search(
            SearchGroup(
                keyword=data.keyword,
                status=data.status,
                owner_kind=data.owner_kind,
                owner_id=data.owner_id,
                group_ids=None,
                deleted=data.deleted,
                sort_by=data.sort_by,
                order=data.order,
            ),
            data.page_size, data.page)
        groups = result.data or []
        owners = await self.owner_refs.build_many(groups)
        return PageResult(
            page=result.page,
            page_size=result.page_size,
            total=result.total,
            data=[
                GroupOut.from_domain(group, owner=owners[group.id])
                for group in groups
            ],
        )

    @requires_permission('collaboration:group:admin_read')
    @requires_session
    async def get_admin_group(self, group_id: GroupId,
                              current_user: CurrentUser) -> GroupOut:
        group = await self.group_repo.get(group_id, include_deleted=True)
        if group is None:
            raise GroupNotFoundException('组不存在')
        return GroupOut.from_domain(group, owner=await self.owner_refs.build(group))

    # ---------------- 写 ----------------

    @requires_permission('collaboration:group:create')
    async def create_group(self, data: CreateGroupIn, current_user: CurrentUser,
                           request_meta: RequestMeta | None = None) -> GroupOut:
        """建组：创建者即 user owner；引擎写 owner 关系，不写成员行。"""
        async with self.in_transaction():
            group = await self.group_repo.create(Group.create(
                name=data.name,
                description=data.description,
                owner_kind=GroupOwnerKindEnum.USER,
                owner_id=current_user.user_id.value,
                created_by=current_user.user_id,
            ))
            await self.event_bus.publish(GroupOwnerChanged(group_id=group.id.value))
            await self._audit(
                group, 'create', f'创建协作组 {group.name}', current_user, request_meta,
                detail={'description': group.description})
        owner = await self.owner_refs.build(group)
        if owner.name is None:
            owner = GroupOwnerOut(
                kind=GroupOwnerKindEnum.USER,
                id=current_user.user_id.value,
                name=current_user.nickname,
            )
        return GroupOut.from_domain(
            group, owner=owner, my_role=GroupRoleEnum.OWNER)

    @requires_permission('collaboration:group:read')
    async def update_group(self, data: UpdateGroupIn, current_user: CurrentUser,
                           request_meta: RequestMeta | None = None) -> GroupOut:
        async with self.in_transaction():
            group = await self.access.load(data.id)
            await self.access.require(
                current_user, group.id, GroupCapabilityEnum.GROUP_UPDATE)
            provided = data.model_fields_set
            new_name = data.name if 'name' in provided else group.name
            if new_name is None:
                raise InvalidGroupNameException('组名不能为空')
            new_description = (
                data.description if 'description' in provided else group.description)
            before = {'name': group.name, 'description': group.description}
            group.change_profile(new_name, new_description, current_user.user_id)
            await self.group_repo.update(group)
            after = {'name': group.name, 'description': group.description}
            await self._audit(
                group, 'update', f'更新协作组 {group.name}', current_user, request_meta,
                detail={
                    'before': before,
                    'after': after,
                    'changed': [key for key in before if before[key] != after[key]],
                })
        return GroupOut.from_domain(
            group, owner=await self.owner_refs.build(group),
            my_role=await self.access.resolve_role(current_user, group.id))

    @requires_permission('collaboration:group:read')
    async def update_access_policy(self, data: UpdateGroupAccessPolicyIn,
                                   current_user: CurrentUser,
                                   request_meta: RequestMeta | None = None) -> GroupOut:
        """修改发现与加入设置（owner-only）；关闭加入时待审批申请自动失效。"""
        async with self.in_transaction():
            group = await self.access.load(data.id)
            await self.access.require(
                current_user, group.id, GroupCapabilityEnum.GROUP_MANAGE_ACCESS)
            before = {
                'searchable': group.searchable,
                'join_mode': group.join_mode.value,
            }
            turning_off = (
                group.join_mode is not GroupJoinModeEnum.DISABLED
                and data.join_mode is GroupJoinModeEnum.DISABLED)
            group.change_access_policy(
                data.searchable, data.join_mode, current_user.user_id)
            await self.group_repo.update(group)
            invalidated = 0
            if turning_off:
                invalidated = await self._invalidate_join_requests(
                    group.id, '组已关闭加入申请', current_user.user_id)
            after = {
                'searchable': group.searchable,
                'join_mode': group.join_mode.value,
            }
            await self._audit(
                group, 'update_access',
                f'更新协作组 {group.name} 的发现与加入设置',
                current_user, request_meta,
                detail={
                    'before': before,
                    'after': after,
                    'changed': [key for key in before if before[key] != after[key]],
                    'invalidated_join_requests': invalidated,
                })
        return GroupOut.from_domain(
            group, owner=await self.owner_refs.build(group),
            my_role=await self.access.resolve_role(current_user, group.id))

    @requires_permission('collaboration:group:read')
    async def archive_group(self, group_id: GroupId, current_user: CurrentUser,
                            request_meta: RequestMeta | None = None) -> GroupOut:
        async with self.in_transaction():
            group = await self.access.load(group_id)
            await self.access.require(
                current_user, group.id, GroupCapabilityEnum.GROUP_ARCHIVE)
            group.archive(current_user.user_id)
            await self.group_repo.update(group)
            invalidated = await self._invalidate_join_requests(
                group.id, '组已归档', current_user.user_id)
            await self._audit(
                group, 'archive', f'归档协作组 {group.name}', current_user, request_meta,
                detail={'invalidated_join_requests': invalidated})
        return GroupOut.from_domain(
            group, owner=await self.owner_refs.build(group),
            my_role=await self.access.resolve_role(current_user, group.id))

    @requires_permission('collaboration:group:read')
    async def unarchive_group(self, group_id: GroupId, current_user: CurrentUser,
                              request_meta: RequestMeta | None = None) -> GroupOut:
        async with self.in_transaction():
            group = await self.access.load(group_id)
            await self.access.require(
                current_user, group.id, GroupCapabilityEnum.GROUP_UNARCHIVE)
            group.unarchive(current_user.user_id)
            await self.group_repo.update(group)
            await self._audit(
                group, 'unarchive', f'取消归档协作组 {group.name}',
                current_user, request_meta)
        return GroupOut.from_domain(
            group, owner=await self.owner_refs.build(group),
            my_role=await self.access.resolve_role(current_user, group.id))

    @requires_permission('collaboration:group:read')
    async def transfer_group_owner(self, data: TransferGroupOwnerIn,
                                   current_user: CurrentUser,
                                   request_meta: RequestMeta | None = None) -> GroupOut:
        async with self.in_transaction():
            group = await self.access.load(data.group_id)
            await self.access.require(
                current_user, group.id, GroupCapabilityEnum.GROUP_TRANSFER_OWNER)
            await self.ownership_service.ensure_can_transfer_owner(
                group, data.owner_kind, data.owner_id)
            previous_kind = group.owner_kind
            previous_id = group.owner_id
            before = {'kind': previous_kind.value, 'id': str(previous_id)}
            group.transfer_owner(data.owner_kind, data.owner_id, current_user.user_id)
            await self.group_repo.update(group)
            await self.event_bus.publish(GroupOwnerChanged(group_id=group.id.value))
            await self._audit(
                group, 'transfer_owner', f'转让协作组 {group.name} 的群主',
                current_user, request_meta,
                detail={
                    'before': before,
                    'after': {'kind': group.owner_kind.value,
                              'id': str(group.owner_id)},
                })
        return GroupOut.from_domain(
            group, owner=await self.owner_refs.build(group),
            my_role=await self.access.resolve_role(current_user, group.id))

    @requires_permission('collaboration:group:read')
    async def dissolve_group(self, group_id: GroupId, current_user: CurrentUser,
                             request_meta: RequestMeta | None = None) -> None:
        """解散 = 组软删 + 成员 / 参与关系 / 活跃请求级联软删 + 引擎关系清理。

        跨模块资源（工具产物等）的级联留给资源模块通过事件接入，不在此硬编码。
        """
        operator = current_user.user_id
        async with self.in_transaction():
            group = await self.access.load(group_id)
            await self.access.require(
                current_user, group.id, GroupCapabilityEnum.GROUP_DISSOLVE)
            await self.ownership_service.ensure_dissolvable(group)

            group.dissolve(operator)
            await self.group_repo.update(group)

            members = await self.member_repo.get_by_group_id(group.id)
            for member in members:
                member.delete(operator)
                await self.member_repo.update(member)

            relations = {
                relation.id: relation
                for relation in [
                    *await self.relation_repo.get_by_source(group.id),
                    *await self.relation_repo.get_by_target(group.id),
                ]
            }
            for relation in relations.values():
                relation.delete(operator)
                await self.relation_repo.update(relation)

            requests = {
                request.id: request
                for request in [
                    *await self.request_repo.get_by_source(group.id, active_only=True),
                    *await self.request_repo.get_by_target(group.id, active_only=True),
                ]
            }
            for request in requests.values():
                request.cancel(operator)
                await self.request_repo.update(request)

            transfers = {
                transfer.id: transfer
                for transfer in [
                    *await self.transfer_repo.get_by_source_groups(
                        [group.id],
                        status=GroupResourceTransferStatusEnum.PENDING),
                    *await self.transfer_repo.get_by_target_groups(
                        [group.id],
                        status=GroupResourceTransferStatusEnum.PENDING),
                ]
            }
            for transfer in transfers.values():
                transfer.invalidate('组已解散', operator)
                await self.transfer_repo.update(transfer)

            invalidated_join_requests = await self._invalidate_join_requests(
                group.id, '组已解散', operator)

            await self._audit(
                group, 'dissolve', f'解散协作组 {group.name}', current_user, request_meta,
                detail={
                    'members': len(members),
                    'relations': len(relations),
                    'requests': len(requests),
                    'transfers': len(transfers),
                    'join_requests': invalidated_join_requests,
                })

            # 模块级联清理 + 引擎投影都订阅该事件；与解散同事务写入 outbox（at-least-once）
            await self.event_bus.publish(GroupDissolved(
                group_id=group.id.value, operator_id=operator))

    # 管理侧只认功能码 + 会话：group 无 dept 归属，不叠 dept data_scope
    # （避免为了管组在 dept 侧意外拿到 ALL）。
    @requires_permission('collaboration:group:admin_restore')
    @requires_session
    async def restore_groups(self, group_ids: list[GroupId],
                             current_user: CurrentUser,
                             request_meta: RequestMeta | None = None) -> None:
        """管理侧批量恢复（单条传 `[id]`）：复活组行 + 随解散级联软删的成员 / 关系。

        只复活 `deleted_at >= 组.deleted_at` 的行（解散时级联删除的那批）；
        此前被单独移除的成员 / 关系保留删除状态，请求与转移终态不回滚。
        参与关系的对端组若仍处于删除态则暂不复活，避免把权限投到已解散的组。
        """
        ids = list({group_id.value: group_id for group_id in group_ids}.values())

        async with self.in_transaction():
            groups = await self._load_groups(ids, include_deleted=True)

            for group in groups:
                if not group.is_deleted:
                    raise GroupNotDeletedException(
                        f'组未被解散，无需恢复：{group.name}')

            # 先恢复组行；两阶段处理让 owner 校验与级联判定能看到本批其他组已复活
            dissolved_at = {group.id: group.deleted_at for group in groups}
            for group in groups:
                group.restore(current_user.user_id)
                await self.group_repo.update(group)

            for group in groups:
                if (group.owner_kind is GroupOwnerKindEnum.GROUP
                        and await self.group_repo.get(
                            GroupId(group.owner_id)) is None):
                    raise GroupOwnerTargetNotFoundException(
                        '群主所在的组已删除，请先恢复该组')

            restored_members = 0
            restored_relations = 0
            for group in groups:
                deleted_at = dissolved_at[group.id]
                if deleted_at is None:
                    continue
                members = await self.member_repo.get_by_group_id(
                    group.id, include_deleted=True)
                for member in members:
                    if (member.is_deleted and member.deleted_at is not None
                            and member.deleted_at >= deleted_at):
                        member.restore(current_user.user_id)
                        await self.member_repo.update(member)
                        restored_members += 1

                relations = {
                    relation.id: relation
                    for relation in [
                        *await self.relation_repo.get_by_source(
                            group.id, include_deleted=True),
                        *await self.relation_repo.get_by_target(
                            group.id, include_deleted=True),
                    ]
                }
                for relation in relations.values():
                    if not (relation.is_deleted
                            and relation.deleted_at is not None
                            and relation.deleted_at >= deleted_at):
                        continue
                    other_group_id = (
                        relation.target_group_id
                        if relation.source_group_id == group.id
                        else relation.source_group_id)
                    if await self.group_repo.get(other_group_id) is None:
                        continue
                    relation.restore(current_user.user_id)
                    await self.relation_repo.update(relation)
                    restored_relations += 1

            await self._audit_batch_groups(
                groups, 'restore', current_user, request_meta,
                detail={
                    'restored_members': restored_members,
                    'restored_relations': restored_relations,
                })

            # 引擎投影按当前 DB 事实重放 owner / 成员 / 关系；模块可自行复活资源
            for group in groups:
                await self.event_bus.publish(GroupRestored(
                    group_id=group.id.value, operator_id=current_user.user_id))

    @requires_permission('collaboration:group:admin_hard_delete')
    @requires_session
    async def hard_delete_groups(self, group_ids: list[GroupId],
                                 current_user: CurrentUser,
                                 request_meta: RequestMeta | None = None) -> None:
        """管理侧批量彻底删除（单条传 `[id]`）：仅限已解散组，单事务 all-or-nothing。

        级联硬删组成员 / 参与关系 / 请求 / 转移 / 资源索引 / 共享行；
        **不跨模块删除模块资源**：模块经 `GroupHardDeleted` 订阅后自行清理。
        逐对象写完整快照审计；失败写 1 条批次级失败审计（回滚后另开事务）。
        """
        ids = list({group_id.value: group_id for group_id in group_ids}.values())

        failed_id: GroupId | None = None
        try:
            async with self.in_transaction():
                groups = await self._load_groups(ids, include_deleted=True)
                for group in groups:
                    if not group.is_deleted:
                        raise GroupNotDeletedException(
                            f'只能彻底删除已解散的组：{group.name}')
                await self._ensure_hard_deletable(groups)

                member_ids: set = set()
                relation_ids: set = set()
                request_ids: set = set()
                join_request_ids: set = set()
                transfer_ids: set = set()
                resource_ids: set = set()
                share_ids: set = set()
                resources_to_purge: dict = {}
                snapshots: list[tuple[Group, dict[str, Any]]] = []

                for group in groups:
                    failed_id = group.id
                    members = await self.member_repo.get_by_group_id(
                        group.id, include_deleted=True)
                    relations = {
                        relation.id: relation
                        for relation in [
                            *await self.relation_repo.get_by_source(
                                group.id, include_deleted=True),
                            *await self.relation_repo.get_by_target(
                                group.id, include_deleted=True),
                        ]
                    }
                    requests = {
                        request.id: request
                        for request in [
                            *await self.request_repo.get_by_source(
                                group.id, include_deleted=True),
                            *await self.request_repo.get_by_target(
                                group.id, include_deleted=True),
                        ]
                    }
                    join_requests = await self.join_request_repo.get_by_group(
                        group.id, include_deleted=True)
                    transfers = {
                        transfer.id: transfer
                        for transfer in [
                            *await self.transfer_repo.get_by_source_groups(
                                [group.id], include_deleted=True),
                            *await self.transfer_repo.get_by_target_groups(
                                [group.id], include_deleted=True),
                        ]
                    }
                    resources = await self.resource_repo.get_by_group_id(
                        group.id, include_deleted=True)
                    shares = {
                        share.id: share
                        for share in await self.share_repo.get_by_target_group(
                            group.id, include_deleted=True)
                    }
                    for resource in resources:
                        for share in await self.share_repo.get_by_resource(
                                resource.module_code, resource.resource_type,
                                resource.resource_id, include_deleted=True):
                            shares[share.id] = share

                    member_ids.update(member.id for member in members)
                    relation_ids.update(relations)
                    request_ids.update(requests)
                    join_request_ids.update(request.id for request in join_requests)
                    transfer_ids.update(transfers)
                    resource_ids.update(resource.id for resource in resources)
                    resources_to_purge.update(
                        {resource.id: resource for resource in resources})
                    share_ids.update(shares)

                    snapshots.append((group, {
                        'group': self._group_snapshot(group),
                        'member_ids': [str(member.id.value) for member in members],
                        'relation_ids': [str(relation_id.value)
                                         for relation_id in relations],
                        'request_ids': [str(request_id.value)
                                        for request_id in requests],
                        'join_request_ids': [str(request_id.value)
                                             for request_id in join_requests],
                        'transfer_ids': [str(transfer_id.value)
                                         for transfer_id in transfers],
                        'resource_ids': [str(resource.id.value)
                                         for resource in resources],
                        'share_ids': [str(share_id.value) for share_id in shares],
                    }))

                if member_ids:
                    await self.member_repo.hard_delete(list(member_ids))
                if relation_ids:
                    await self.relation_repo.hard_delete(list(relation_ids))
                if request_ids:
                    await self.request_repo.hard_delete(list(request_ids))
                if join_request_ids:
                    await self.join_request_repo.hard_delete(list(join_request_ids))
                if transfer_ids:
                    await self.transfer_repo.hard_delete(list(transfer_ids))
                if resource_ids:
                    await self.resource_repo.hard_delete(list(resource_ids))
                if share_ids:
                    await self.share_repo.hard_delete(list(share_ids))
                await self.group_repo.hard_delete([group.id for group in groups])

                for group, snapshot in snapshots:
                    await self._audit_hard_delete(
                        group, snapshot, current_user, request_meta)

                # 组自有资源：逐个清掉 resource 对象上的全部引擎关系
                # （creator / owner_group / visible_to_* / viewer_user / viewer_group）。
                for resource in resources_to_purge.values():
                    await self.event_bus.publish(GroupResourceRemoved(
                        module_code=resource.module_code,
                        resource_type=resource.resource_type,
                        resource_id=resource.resource_id,
                    ))

                # 组本身 + 外部资源共享给该组的 viewer_group 边：幂等 purge
                for group in groups:
                    await self.event_bus.publish(GroupHardDeleted(
                        group_id=group.id.value, operator_id=current_user.user_id))
        except BusinessBaseException as exc:
            await self._write_batch_failure_audit(
                'hard_delete', ids, current_user, request_meta, exc, failed_id)
            raise

    # ---------------- 内部 ----------------

    async def _invalidate_join_requests(self, group_id: GroupId, reason: str,
                                        operator_id) -> int:
        """把组内全部 pending 入组申请置为失效，返回条数。"""
        pendings = await self.join_request_repo.get_by_group(
            group_id, status=GroupJoinRequestStatusEnum.PENDING)
        for request in pendings:
            request.invalidate(reason, operator_id)
            await self.join_request_repo.update(request)
        return len(pendings)

    async def _load_groups(self, ids: list[GroupId], *,
                           include_deleted: bool) -> list[Group]:
        groups = await self.group_repo.get_by_ids(ids, include_deleted=include_deleted)
        by_id = {group.id.value: group for group in groups}
        missing = [group_id for group_id in ids
                   if group_id.value not in by_id]
        if missing:
            joined = ', '.join(str(group_id.value) for group_id in missing)
            raise GroupNotFoundException(f'组不存在：{joined}')
        return [by_id[group_id.value] for group_id in ids]

    async def _ensure_hard_deletable(self, groups: list[Group]) -> None:
        """仍有组（含已删）以它们为 owner 时拒绝，避免硬删后留下悬空 owner。"""
        group_ids = {group.id for group in groups}
        owned = await self.group_repo.get_owned_by_groups(
            [group.id for group in groups], include_deleted=True)
        dangling = [group for group in owned if group.id not in group_ids]
        if dangling:
            names = '、'.join(group.name for group in dangling[:5])
            raise GroupHasOwnedGroupsException(
                f'仍有组以这些组为群主，请先处理：{names}')

    @staticmethod
    def _group_snapshot(group: Group) -> dict[str, Any]:
        return {
            'id': str(group.id.value),
            'name': group.name,
            'description': group.description,
            'owner_kind': group.owner_kind.value,
            'owner_id': str(group.owner_id),
            'status': group.status.value,
            'searchable': group.searchable,
            'join_mode': group.join_mode.value,
            'created_at': group.created_at.isoformat(),
            'created_by': str(group.created_by),
            'updated_at': (group.updated_at.isoformat()
                           if group.updated_at else None),
            'updated_by': (str(group.updated_by)
                           if group.updated_by else None),
            'deleted_at': (group.deleted_at.isoformat()
                           if group.deleted_at else None),
            'deleted_by': (str(group.deleted_by)
                           if group.deleted_by else None),
        }

    async def _audit_hard_delete(self, group: Group, snapshot: dict[str, Any],
                                 current_user: CurrentUser,
                                 request_meta: RequestMeta | None) -> None:
        await self.audit_log_writer.write(
            resource='group',
            action='hard_delete',
            summary=f'彻底删除协作组 {group.name}',
            current_user=current_user,
            request_meta=request_meta,
            target_type='group',
            target_id=str(group.id.value),
            target_name=group.name,
            detail=snapshot,
        )

    async def _write_batch_failure_audit(
            self, action: str, ids: list[GroupId], current_user: CurrentUser,
            request_meta: RequestMeta | None, exc: BusinessBaseException,
            failed_id: GroupId | None) -> None:
        single = len(ids) == 1
        try:
            async with self.in_transaction():
                await self.audit_log_writer.write(
                    resource='group',
                    action=action,
                    summary=('彻底删除协作组失败' if single
                             else f'批量彻底删除协作组失败（请求 {len(ids)} 个）'),
                    current_user=current_user,
                    request_meta=request_meta,
                    target_type='group',
                    target_id=str(ids[0].value) if single else None,
                    detail={
                        'requested_ids': [str(group_id.value)
                                          for group_id in ids],
                        'count': len(ids),
                        'failed_id': (str(failed_id.value)
                                      if failed_id else None),
                    },
                    success=False,
                    error_code=exc.code,
                    error_message=str(exc),
                )
        except Exception:
            logger.opt(exception=True).warning('批量组操作失败审计写入失败')

    async def _audit_batch_groups(self, groups: list[Group], action: str,
                                  current_user: CurrentUser,
                                  request_meta: RequestMeta | None,
                                  detail: dict[str, Any] | None = None) -> None:
        single = len(groups) == 1
        label = {'restore': '恢复'}.get(action, action)
        await self.audit_log_writer.write(
            resource='group',
            action=action,
            summary=(f'{label}协作组 {groups[0].name}' if single
                     else f'批量{label}协作组 {len(groups)} 个'),
            current_user=current_user,
            request_meta=request_meta,
            target_type='group',
            target_id=str(groups[0].id.value) if single else None,
            target_name=groups[0].name if single else None,
            detail={
                'group_ids': [str(group.id.value) for group in groups],
                'count': len(groups),
                **(detail or {}),
            },
        )

    async def _audit(self, group: Group, action: str, summary: str,
                     current_user: CurrentUser, request_meta: RequestMeta | None,
                     detail: dict[str, Any] | None = None) -> None:
        await self.audit_log_writer.write(
            resource='group',
            action=action,
            summary=summary,
            current_user=current_user,
            request_meta=request_meta,
            target_type='group',
            target_id=str(group.id.value),
            target_name=group.name,
            detail=detail,
        )
