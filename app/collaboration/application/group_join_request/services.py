"""协作组发现与入组申请用例：发现搜索 / 预览 / 加入 / 审批 / 我的申请。

职责划分：
- 发现：DB-only 搜索 `searchable=true` 且 ACTIVE 的组；非成员预览仅在
  `searchable` 或 `join_mode != disabled` 时可见（否则按不存在处理）；
- 加入：`direct` 直接建 member（复用成员复活逻辑并投影引擎）；`approval` 建 pending 申请；
- 审批：manager+（`group_manage_members`）通过 / 拒绝；通过时建 member 并投影引擎；
- 策略修改（owner-only）在 `GroupApplicationService.update_access_policy`。
"""
from collections.abc import Sequence
from typing import Any

from app.collaboration.application.common.decorators import requires_permission
from app.collaboration.application.common.exceptions import (
    CollaborationPermissionDeniedException,
)
from app.collaboration.application.common.ports import AuditLogWriterPort
from app.collaboration.application.common.services import (
    GroupAccessService,
    GroupOwnerRefService,
    GroupRefService,
    UserRefService,
)
from app.collaboration.application.group.exceptions import GroupNotFoundException
from app.collaboration.application.group_join_request.dto import (
    DiscoverGroupsIn,
    GetJoinRequestsIn,
    GroupJoinRequestOut,
    GroupPreviewOut,
    JoinGroupIn,
    JoinGroupOut,
)
from app.collaboration.application.group_join_request.enums import (
    JoinGroupOutcomeEnum,
)
from app.collaboration.application.group_join_request.exceptions import (
    GroupJoinRequestInvalidatedException,
    GroupJoinRequestNotFoundException,
)
from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.repositories import GroupRepository, SearchGroup
from app.collaboration.domain.group_join_request.entities import GroupJoinRequest
from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.collaboration.domain.group_join_request.repositories import (
    GroupJoinRequestRepository,
)
from app.collaboration.domain.group_member.entities import GroupMember
from app.collaboration.domain.group_member.events import GroupMemberChanged
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.shared.enums import (
    GroupJoinModeEnum,
    GroupOwnerKindEnum,
    GroupRoleEnum,
    GroupStatusEnum,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupJoinRequestId,
)
from app.contracts.iam import CurrentUser, UserId
from app.core.application.dto import RequestMeta
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType
from app.core.exceptions import UniqueConstraintException
from app.core.utils.schemas import PageResult


class GroupJoinRequestApplicationService:
    """组发现、加入与入组申请审批。"""

    def __init__(self, *, in_transaction: InTransactionType,
                 group_repo: GroupRepository,
                 member_repo: GroupMemberRepository,
                 join_request_repo: GroupJoinRequestRepository,
                 access: GroupAccessService,
                 event_bus: EventBus,
                 group_refs: GroupRefService,
                 user_refs: UserRefService,
                 owner_refs: GroupOwnerRefService,
                 audit_log_writer: AuditLogWriterPort) -> None:
        self.in_transaction = in_transaction
        self.group_repo = group_repo
        self.member_repo = member_repo
        self.join_request_repo = join_request_repo
        self.access = access
        self.event_bus = event_bus
        self.group_refs = group_refs
        self.user_refs = user_refs
        self.owner_refs = owner_refs
        self.audit_log_writer = audit_log_writer

    # ---------------- 发现 ----------------

    @requires_permission('collaboration:group:read')
    async def discover_groups(self, data: DiscoverGroupsIn,
                              current_user: CurrentUser
                              ) -> PageResult[GroupPreviewOut]:
        """发现列表：只搜 `searchable=true` 且 ACTIVE 的组；空关键词 = 浏览全部。

        注：空关键词返回全部是当前取舍，后续可能改为 QQ 式「不输入不返回 / 推荐组」。
        """
        keyword = (data.keyword or '').strip() or None
        result = await self.group_repo.search(
            SearchGroup(
                keyword=keyword,
                status=GroupStatusEnum.ACTIVE,
                searchable=True,
            ),
            data.page_size, data.page,
        )
        groups = result.data or []
        return PageResult(
            page=result.page,
            page_size=result.page_size,
            total=result.total,
            data=await self._build_previews(groups, current_user),
        )

    @requires_permission('collaboration:group:read')
    async def get_group_preview(self, group_id: GroupId,
                                current_user: CurrentUser) -> GroupPreviewOut:
        """单个组的公开精简信息：成员可见；非成员需 `searchable` 或开放加入。"""
        group = await self.group_repo.get(group_id)
        if group is None:
            raise GroupNotFoundException('组不存在')
        if not self._is_discoverable(group):
            direct_member = await self._is_member(group, current_user.user_id)
            visible = direct_member or await self.access.can(
                current_user, group.id, GroupCapabilityEnum.GROUP_VIEW)
            if not visible:
                raise GroupNotFoundException('组不存在')
        return (await self._build_previews([group], current_user))[0]

    # ---------------- 加入 ----------------

    @requires_permission('collaboration:group:read')
    async def join_group(self, group_id: GroupId, data: JoinGroupIn,
                         current_user: CurrentUser,
                         request_meta: RequestMeta | None = None) -> JoinGroupOut:
        outcome: JoinGroupOutcomeEnum
        request: GroupJoinRequest | None = None
        try:
            async with self.in_transaction():
                group = await self.access.load(group_id)
                group.ensure_accepts_join()
                if await self._is_member(group, current_user.user_id):
                    await self._invalidate_pending(
                        group.id, current_user.user_id, '已是组成员',
                        current_user.user_id)
                    outcome = JoinGroupOutcomeEnum.ALREADY_MEMBER
                elif group.join_mode is GroupJoinModeEnum.DIRECT:
                    member = await self._upsert_member(
                        group, current_user.user_id, current_user.user_id)
                    await self._invalidate_pending(
                        group.id, current_user.user_id, '已直接加入',
                        current_user.user_id)
                    await self._audit_member_join(
                        group, member, current_user, request_meta)
                    outcome = JoinGroupOutcomeEnum.JOINED
                else:
                    pendings = await self.join_request_repo.get_by_group_and_user(
                        group.id, current_user.user_id,
                        status=GroupJoinRequestStatusEnum.PENDING)
                    if pendings:
                        request = pendings[0]
                    else:
                        request = await self.join_request_repo.create(
                            GroupJoinRequest.create(
                                group_id=group.id,
                                user_id=current_user.user_id,
                                message=data.message,
                                created_by=current_user.user_id,
                            ))
                    outcome = JoinGroupOutcomeEnum.PENDING
        except UniqueConstraintException:
            # 并发：另一请求已建立成员 / 已有 pending；回滚后按当前事实返回
            group = await self.access.load(group_id)
            if await self._is_member(group, current_user.user_id):
                return JoinGroupOut(status=JoinGroupOutcomeEnum.ALREADY_MEMBER)
            pendings = await self.join_request_repo.get_by_group_and_user(
                group.id, current_user.user_id,
                status=GroupJoinRequestStatusEnum.PENDING)
            if pendings:
                return JoinGroupOut(
                    status=JoinGroupOutcomeEnum.PENDING,
                    request=(await self._to_out_many([pendings[0]]))[0],
                )
            raise
        return JoinGroupOut(
            status=outcome,
            request=(await self._to_out_many([request]))[0] if request else None,
        )

    # ---------------- 审批 / 我的申请 ----------------

    @requires_permission('collaboration:group:read')
    async def list_group_join_requests(
            self, group_id: GroupId, data: GetJoinRequestsIn,
            current_user: CurrentUser) -> list[GroupJoinRequestOut]:
        group = await self.access.load(group_id)
        await self.access.require(
            current_user, group.id, GroupCapabilityEnum.GROUP_MANAGE_MEMBERS)
        requests = await self.join_request_repo.get_by_group(
            group.id, status=data.status)
        return await self._to_out_many(requests)

    @requires_permission('collaboration:group:read')
    async def list_my_join_requests(
            self, data: GetJoinRequestsIn, current_user: CurrentUser
    ) -> list[GroupJoinRequestOut]:
        requests = await self.join_request_repo.get_by_user(
            current_user.user_id, status=data.status)
        return await self._to_out_many(requests)

    @requires_permission('collaboration:group:read')
    async def approve_join_request(
            self, group_id: GroupId, request_id: GroupJoinRequestId,
            current_user: CurrentUser,
            request_meta: RequestMeta | None = None) -> GroupJoinRequestOut:
        invalidated = False
        try:
            async with self.in_transaction():
                group = await self.access.load(group_id)
                await self.access.require(
                    current_user, group.id,
                    GroupCapabilityEnum.GROUP_MANAGE_MEMBERS)
                request = await self._load_for_group(group_id, request_id)
                if group.is_archived:
                    await self._invalidate_request(
                        group, request, '组已归档，本次审批失效',
                        current_user, request_meta)
                    invalidated = True
                elif await self._is_member(group, request.user_id):
                    await self._invalidate_request(
                        group, request, '用户已是组成员，本次审批失效',
                        current_user, request_meta)
                    invalidated = True
                else:
                    member = await self._upsert_member(
                        group, request.user_id, current_user.user_id)
                    label = await self._user_label(request.user_id)
                    request.accept(current_user.user_id)
                    await self.join_request_repo.update(request)
                    await self._audit_request(
                        group, request, 'approve',
                        f'通过 {label} 加入协作组 {group.name}',
                        current_user, request_meta,
                        detail={
                            'member_id': str(member.id.value),
                            'role': member.role.value,
                        })
        except UniqueConstraintException as exc:
            # 并发：另一事务已建立成员；回滚后在新事务里把本次审批置为失效
            await self._invalidate_on_conflict(
                group_id, request_id, current_user, request_meta)
            raise GroupJoinRequestInvalidatedException(
                '用户已是组成员，本次审批失效') from exc
        if invalidated:
            raise GroupJoinRequestInvalidatedException('本次审批已失效')
        return (await self._to_out_many([request]))[0]

    @requires_permission('collaboration:group:read')
    async def reject_join_request(
            self, group_id: GroupId, request_id: GroupJoinRequestId,
            current_user: CurrentUser,
            request_meta: RequestMeta | None = None) -> GroupJoinRequestOut:
        async with self.in_transaction():
            group = await self.access.load(group_id)
            await self.access.require(
                current_user, group.id, GroupCapabilityEnum.GROUP_MANAGE_MEMBERS)
            request = await self._load_for_group(group_id, request_id)
            label = await self._user_label(request.user_id)
            request.reject(current_user.user_id)
            await self.join_request_repo.update(request)
            await self._audit_request(
                group, request, 'reject',
                f'拒绝 {label} 加入协作组 {group.name}',
                current_user, request_meta)
        return (await self._to_out_many([request]))[0]

    @requires_permission('collaboration:group:read')
    async def cancel_join_request(
            self, group_id: GroupId, request_id: GroupJoinRequestId,
            current_user: CurrentUser) -> GroupJoinRequestOut:
        async with self.in_transaction():
            await self.access.load(group_id)
            request = await self._load_for_group(group_id, request_id)
            if request.user_id != current_user.user_id:
                raise CollaborationPermissionDeniedException('只能取消自己的入组申请')
            request.cancel(current_user.user_id)
            await self.join_request_repo.update(request)
        return (await self._to_out_many([request]))[0]

    # ---------------- 内部 ----------------

    @staticmethod
    def _is_discoverable(group: Group) -> bool:
        """公开可见：可被搜索，或开放了加入（链接访问）。"""
        return group.searchable or group.join_mode is not GroupJoinModeEnum.DISABLED

    async def _build_previews(
            self, groups: Sequence[Group], current_user: CurrentUser
    ) -> list[GroupPreviewOut]:
        if not groups:
            return []
        group_ids = [group.id for group in groups]
        owners = await self.owner_refs.build_many(groups)
        counts = await self.member_repo.count_by_group_ids(group_ids)
        memberships = await self.member_repo.get_by_user_id(current_user.user_id)
        member_group_ids = {member.group_id for member in memberships}
        pending = await self.join_request_repo.get_by_group_ids_and_user(
            group_ids, current_user.user_id,
            status=GroupJoinRequestStatusEnum.PENDING)
        pending_group_ids = {request.group_id for request in pending}
        previews: list[GroupPreviewOut] = []
        for group in groups:
            owner = owners[group.id]
            is_member = (
                group.is_owned_by_user(current_user.user_id)
                or group.id in member_group_ids)
            member_count = counts.get(group.id, 0) + (
                1 if group.owner_kind is GroupOwnerKindEnum.USER else 0)
            previews.append(GroupPreviewOut.from_domain(
                group,
                owner=owner,
                member_count=member_count,
                is_member=is_member,
                has_pending_request=group.id in pending_group_ids,
            ))
        return previews

    async def _is_member(self, group: Group, user_id: UserId) -> bool:
        if group.is_owned_by_user(user_id):
            return True
        return await self.member_repo.get_by_group_and_user(
            group.id, user_id) is not None

    async def _upsert_member(self, group: Group, user_id: UserId,
                             operator_id: UserId) -> GroupMember:
        existing = await self.member_repo.get_by_group_and_user(
            group.id, user_id, include_deleted=True)
        if existing is not None and not existing.is_deleted:
            return existing
        if existing is not None:
            existing.activate(GroupRoleEnum.MEMBER, operator_id)
            member = await self.member_repo.update(existing)
        else:
            member = await self.member_repo.create(GroupMember.create(
                group_id=group.id,
                user_id=user_id,
                role=GroupRoleEnum.MEMBER,
                created_by=operator_id,
            ))
        await self.event_bus.publish(GroupMemberChanged(
            group_id=group.id.value, user_id=member.user_id))
        return member

    async def _invalidate_pending(self, group_id: GroupId, user_id: UserId,
                                  reason: str, operator_id: UserId) -> int:
        pendings = await self.join_request_repo.get_by_group_and_user(
            group_id, user_id, status=GroupJoinRequestStatusEnum.PENDING)
        for request in pendings:
            request.invalidate(reason, operator_id)
            await self.join_request_repo.update(request)
        return len(pendings)

    async def _invalidate_request(self, group: Group, request: GroupJoinRequest,
                                  reason: str, current_user: CurrentUser,
                                  request_meta: RequestMeta | None) -> None:
        label = await self._user_label(request.user_id)
        request.invalidate(reason, current_user.user_id)
        await self.join_request_repo.update(request)
        await self._audit_request(
            group, request, 'invalidate', f'入组申请失效：{label}',
            current_user, request_meta, detail={'reason': reason})

    async def _invalidate_on_conflict(
            self, group_id: GroupId, request_id: GroupJoinRequestId,
            current_user: CurrentUser,
            request_meta: RequestMeta | None) -> None:
        """唯一冲突回滚后，在新事务里把当前审批置为失效。"""
        async with self.in_transaction():
            request = await self.join_request_repo.get(request_id)
            if (request is None or request.group_id != group_id
                    or not request.is_pending):
                return
            group = await self.access.load(group_id)
            await self._invalidate_request(
                group, request, '用户已是组成员，本次审批失效',
                current_user, request_meta)

    async def _load_for_group(self, group_id: GroupId,
                              request_id: GroupJoinRequestId) -> GroupJoinRequest:
        request = await self.join_request_repo.get(request_id)
        if request is None or request.group_id != group_id:
            raise GroupJoinRequestNotFoundException('入组申请不存在或已删除')
        return request

    async def _to_out_many(
            self, requests: list[GroupJoinRequest]
    ) -> list[GroupJoinRequestOut]:
        if not requests:
            return []
        refs = await self.group_refs.build(
            request.group_id for request in requests)
        users = await self.user_refs.build(
            request.user_id for request in requests)
        return [
            GroupJoinRequestOut.from_domain(
                request,
                group=refs.get(request.group_id),
                applicant=users.get(request.user_id),
            )
            for request in requests
        ]

    async def _user_label(self, user_id: UserId) -> str:
        users = await self.user_refs.build([user_id])
        ref = users.get(user_id)
        if ref is not None:
            return ref.nickname or ref.username or str(user_id.value)
        return str(user_id.value)

    async def _audit_member_join(self, group: Group, member: GroupMember,
                                 current_user: CurrentUser,
                                 request_meta: RequestMeta | None) -> None:
        label = await self._user_label(member.user_id)
        await self.audit_log_writer.write(
            resource='group_member',
            action='join',
            summary=f'加入协作组 {group.name}',
            current_user=current_user,
            request_meta=request_meta,
            target_type='group_member',
            target_id=str(member.id.value),
            target_name=label,
            detail={
                'group_id': str(group.id.value),
                'user_id': str(member.user_id.value),
                'role': member.role.value,
            },
        )

    async def _audit_request(self, group: Group, request: GroupJoinRequest,
                             action: str, summary: str,
                             current_user: CurrentUser,
                             request_meta: RequestMeta | None,
                             detail: dict[str, Any] | None = None) -> None:
        label = await self._user_label(request.user_id)
        await self.audit_log_writer.write(
            resource='group_join_request',
            action=action,
            summary=summary,
            current_user=current_user,
            request_meta=request_meta,
            target_type='group_join_request',
            target_id=str(request.id.value),
            target_name=label,
            detail={
                'group_id': str(group.id.value),
                'user_id': str(request.user_id.value),
                'status': request.status.value,
                'message': request.message,
                **(detail or {}),
            },
        )
