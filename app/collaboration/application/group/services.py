"""组用例：建组 / 查询 / 改名 / 归档 / 转让 / 解散。"""
from typing import Any

from app.core.application.dto import RequestMeta
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType
from app.core.utils.schemas import PageResult
from app.collaboration.application.common.decorators import requires_permission
from app.collaboration.application.common.dto import CurrentUser, GroupOwnerOut
from app.collaboration.application.common.ports import AuditLogWriterPort
from app.collaboration.application.common.services import (
    GroupAccessService,
    GroupOwnerRefService,
)
from app.collaboration.application.group.dto import (
    CreateGroupIn,
    GetGroupsIn,
    GroupOut,
    TransferGroupOwnerIn,
    UpdateGroupIn,
)
from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.events import GroupDissolved, GroupOwnerChanged
from app.collaboration.domain.group.exceptions import InvalidGroupNameException
from app.collaboration.domain.group.repositories import GroupRepository, SearchGroup
from app.collaboration.domain.group.services import GroupOwnershipService
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.group_relation.repositories import GroupRelationRepository
from app.collaboration.domain.group_relation_request.repositories import (
    GroupRelationRequestRepository,
)
from app.collaboration.domain.group_resource_transfer.enums import (
    GroupResourceTransferStatusEnum,
)
from app.collaboration.domain.group_resource_transfer.repositories import (
    GroupResourceTransferRepository,
)
from app.collaboration.domain.shared.enums import GroupOwnerKindEnum, GroupRoleEnum
from app.collaboration.domain.shared.value_objects import GroupId


class GroupApplicationService:
    """组用例。组内 capability 由引擎判定（`GroupAccessService`），超管旁路。"""

    def __init__(self, *, in_transaction: InTransactionType,
                 group_repo: GroupRepository,
                 member_repo: GroupMemberRepository,
                 relation_repo: GroupRelationRepository,
                 request_repo: GroupRelationRequestRepository,
                 transfer_repo: GroupResourceTransferRepository,
                 ownership_service: GroupOwnershipService,
                 access: GroupAccessService,
                 owner_refs: GroupOwnerRefService,
                 audit_log_writer: AuditLogWriterPort,
                 event_bus: EventBus) -> None:
        self.in_transaction = in_transaction
        self.group_repo = group_repo
        self.member_repo = member_repo
        self.relation_repo = relation_repo
        self.request_repo = request_repo
        self.transfer_repo = transfer_repo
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
            group_ids=frozenset(GroupId(group_id) for group_id in visible_ids),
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
                owner_id=current_user.user_id,
                created_by=current_user.user_id,
            ))
            await self.event_bus.publish(GroupOwnerChanged(group_id=group.id.value))
            await self._audit(
                group, 'create', f'创建协作组 {group.name}', current_user, request_meta,
                detail={'description': group.description})
        return GroupOut.from_domain(
            group,
            owner=GroupOwnerOut(kind=GroupOwnerKindEnum.USER,
                                id=current_user.user_id, name=current_user.nickname),
            my_role=GroupRoleEnum.OWNER,
        )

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
    async def archive_group(self, group_id: GroupId, current_user: CurrentUser,
                            request_meta: RequestMeta | None = None) -> GroupOut:
        async with self.in_transaction():
            group = await self.access.load(group_id)
            await self.access.require(
                current_user, group.id, GroupCapabilityEnum.GROUP_ARCHIVE)
            group.archive(current_user.user_id)
            await self.group_repo.update(group)
            await self._audit(
                group, 'archive', f'归档协作组 {group.name}', current_user, request_meta)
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
                group, 'transfer_owner', f'转让协作组 {group.name} 的 owner',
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

            await self._audit(
                group, 'dissolve', f'解散协作组 {group.name}', current_user, request_meta,
                detail={
                    'members': len(members),
                    'relations': len(relations),
                    'requests': len(requests),
                    'transfers': len(transfers),
                })

            # 模块级联清理 + 引擎投影都订阅该事件；与解散同事务写入 outbox（at-least-once）
            await self.event_bus.publish(GroupDissolved(
                group_id=group.id.value, operator_id=operator))

    # ---------------- 内部 ----------------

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
