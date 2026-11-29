"""参与关系请求用例：邀请 / 申请、修改、退回、重提、审批、撤销、删除。

职责划分（两侧都是 owner/manager）：
- 发起侧（INVITE=target / APPLY=source）：创建、改材料、重提、撤销、删除已撤销请求；
- 审批侧（INVITE=source / APPLY=target）：退回修改、通过、拒绝；
- 查看：任一侧成员（GROUP_VIEW）。

通过时在同一事务内写 / 复活 `group_relation`；pending 过期是惰性判断。
"""
from typing import Any

from app.core.application.dto import RequestMeta
from app.core.domain.units_of_work import InTransactionType
from app.collaboration.application.common.config import GroupRelationRequestConfig
from app.collaboration.application.common.decorators import requires_permission
from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.common.ports import AuditLogWriterPort
from app.collaboration.application.common.services import (
    GroupAccessService,
    GroupRefService,
    UserRefService,
)
from app.collaboration.application.group_relation.exceptions import (
    GroupRelationAlreadyExistsException,
)
from app.collaboration.application.group_relation_request.dto import (
    AcceptGroupRelationRequestIn,
    ChangeGroupRelationRequestIn,
    CreateGroupRelationRequestIn,
    GroupRelationRequestOut,
    ReturnGroupRelationRequestIn,
)
from app.collaboration.application.group_relation_request.enums import (
    GroupRelationRequestViewEnum,
)
from app.collaboration.application.group_relation_request.exceptions import (
    GroupRelationRequestAlreadyExistsException,
    GroupRelationRequestNotFoundException,
)
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group_relation.entities import GroupRelation
from app.collaboration.domain.group_relation.repositories import GroupRelationRepository
from app.collaboration.domain.group_relation_request.entities import GroupRelationRequest
from app.collaboration.domain.group_relation_request.enums import (
    GroupRelationRequestDirectionEnum,
    GroupRelationRequestStatusEnum,
)
from app.collaboration.domain.group_relation_request.repositories import (
    GroupRelationRequestRepository,
)
from app.collaboration.domain.shared.enums import GroupRelationRoleEnum
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupRelationRequestId,
    GroupScope,
)


class GroupRelationRequestApplicationService:
    """组参与关系请求。"""

    def __init__(self, *, in_transaction: InTransactionType,
                 request_repo: GroupRelationRequestRepository,
                 relation_repo: GroupRelationRepository,
                 access: GroupAccessService,
                 group_refs: GroupRefService,
                 user_refs: UserRefService,
                 config: GroupRelationRequestConfig,
                 audit_log_writer: AuditLogWriterPort) -> None:
        self.in_transaction = in_transaction
        self.request_repo = request_repo
        self.relation_repo = relation_repo
        self.access = access
        self.group_refs = group_refs
        self.user_refs = user_refs
        self.config = config
        self.audit_log_writer = audit_log_writer

    # ---------------- 读 ----------------

    @requires_permission('collaboration:group:read')
    async def get_requests(self, group_id: GroupId,
                           view: GroupRelationRequestViewEnum,
                           current_user: CurrentUser,
                           scope: GroupScope) -> list[GroupRelationRequestOut]:
        group = await self.access.load(group_id)
        self.access.require(scope, group.id, GroupCapabilityEnum.GROUP_VIEW,
                            current_user=current_user)
        async with self.in_transaction():
            requests = await self._load_involved(group.id)
            for request in requests:
                await self._expire_if_stale(request)
        selected = [request for request in requests
                    if self._matches_view(request, group.id, view)]
        selected.sort(key=lambda request: request.created_at, reverse=True)
        return await self._to_out_many(selected)

    @requires_permission('collaboration:group:read')
    async def get_request(self, request_id: GroupRelationRequestId,
                          current_user: CurrentUser,
                          scope: GroupScope) -> GroupRelationRequestOut:
        request = await self._load(request_id)
        self.access.require_any(
            scope, [request.source_group_id, request.target_group_id],
            GroupCapabilityEnum.GROUP_VIEW, current_user=current_user)
        if request.is_stale(self.config.expire_after):
            async with self.in_transaction():
                request.expire()
                await self.request_repo.update(request)
        return (await self._to_out_many([request]))[0]

    # ---------------- 发起侧 ----------------

    @requires_permission('collaboration:group:read')
    async def create_request(self, data: CreateGroupRelationRequestIn,
                             current_user: CurrentUser, scope: GroupScope,
                             request_meta: RequestMeta | None = None
                             ) -> GroupRelationRequestOut:
        initiator_id, _ = self._sides_of(
            data.direction, data.source_group_id, data.target_group_id)
        async with self.in_transaction():
            await self.access.load(data.source_group_id)
            await self.access.load(data.target_group_id)
            self.access.require(scope, initiator_id,
                                GroupCapabilityEnum.GROUP_MANAGE_RELATIONS,
                                current_user=current_user)

            if await self.request_repo.get_active_by_pair(
                    data.source_group_id, data.target_group_id) is not None:
                raise GroupRelationRequestAlreadyExistsException(
                    '该组对已有待处理的参与关系请求')
            if await self.relation_repo.get_by_source_and_target(
                    data.source_group_id, data.target_group_id) is not None:
                raise GroupRelationAlreadyExistsException('参与关系已存在')

            request = await self.request_repo.create(GroupRelationRequest.create(
                source_group_id=data.source_group_id,
                target_group_id=data.target_group_id,
                direction=data.direction,
                proposed_role=data.proposed_role,
                description=data.description,
                created_by=current_user.user_id,
            ))
            await self._audit(
                request, 'create', '发起组参与关系请求', current_user, request_meta)
        return (await self._to_out_many([request]))[0]

    @requires_permission('collaboration:group:read')
    async def change_material(self, request_id: GroupRelationRequestId,
                              data: ChangeGroupRelationRequestIn,
                              current_user: CurrentUser, scope: GroupScope,
                              request_meta: RequestMeta | None = None
                              ) -> GroupRelationRequestOut:
        async with self.in_transaction():
            request = await self._load(request_id)
            await self._expire_if_stale(request)
            self._require_initiator(scope, request, current_user)
            request.change_material(
                description=data.description,
                proposed_role=data.proposed_role,
                operator_id=current_user.user_id,
            )
            await self.request_repo.update(request)
            await self._audit(
                request, 'change_material', '修改组参与关系请求材料',
                current_user, request_meta)
        return (await self._to_out_many([request]))[0]

    @requires_permission('collaboration:group:read')
    async def resubmit(self, request_id: GroupRelationRequestId,
                       current_user: CurrentUser, scope: GroupScope,
                       request_meta: RequestMeta | None = None
                       ) -> GroupRelationRequestOut:
        async with self.in_transaction():
            request = await self._load(request_id)
            await self._expire_if_stale(request)
            self._require_initiator(scope, request, current_user)
            request.resubmit(current_user.user_id)
            await self.request_repo.update(request)
            await self._audit(
                request, 'resubmit', '重新提交组参与关系请求',
                current_user, request_meta)
        return (await self._to_out_many([request]))[0]

    @requires_permission('collaboration:group:read')
    async def cancel(self, request_id: GroupRelationRequestId,
                     current_user: CurrentUser, scope: GroupScope,
                     request_meta: RequestMeta | None = None) -> GroupRelationRequestOut:
        async with self.in_transaction():
            request = await self._load(request_id)
            await self._expire_if_stale(request)
            self._require_initiator(scope, request, current_user)
            request.cancel(current_user.user_id)
            await self.request_repo.update(request)
            await self._audit(
                request, 'cancel', '撤销组参与关系请求', current_user, request_meta)
        return (await self._to_out_many([request]))[0]

    @requires_permission('collaboration:group:read')
    async def delete(self, request_id: GroupRelationRequestId,
                     current_user: CurrentUser, scope: GroupScope,
                     request_meta: RequestMeta | None = None) -> None:
        """软删已撤销的请求（清理）；终态请求保留历史。"""
        async with self.in_transaction():
            request = await self._load(request_id)
            self._require_initiator(scope, request, current_user)
            request.delete(current_user.user_id)
            await self.request_repo.update(request)
            await self._audit(
                request, 'delete', '删除已撤销的组参与关系请求',
                current_user, request_meta)

    # ---------------- 审批侧 ----------------

    @requires_permission('collaboration:group:read')
    async def return_for_changes(self, request_id: GroupRelationRequestId,
                                 data: ReturnGroupRelationRequestIn,
                                 current_user: CurrentUser, scope: GroupScope,
                                 request_meta: RequestMeta | None = None
                                 ) -> GroupRelationRequestOut:
        async with self.in_transaction():
            request = await self._load(request_id)
            await self._expire_if_stale(request)
            self._require_approver(scope, request, current_user)
            request.return_for_changes(data.reason, current_user.user_id)
            await self.request_repo.update(request)
            await self._audit(
                request, 'return', '退回组参与关系请求修改',
                current_user, request_meta,
                detail={'reason': request.return_reason})
        return (await self._to_out_many([request]))[0]

    @requires_permission('collaboration:group:read')
    async def accept(self, request_id: GroupRelationRequestId,
                     data: AcceptGroupRelationRequestIn,
                     current_user: CurrentUser, scope: GroupScope,
                     request_meta: RequestMeta | None = None
                     ) -> GroupRelationRequestOut:
        async with self.in_transaction():
            request = await self._load(request_id)
            await self._expire_if_stale(request)
            self._require_approver(scope, request, current_user)

            granted_role = data.granted_role or request.proposed_role
            request.accept(granted_role, current_user.user_id)
            relation = await self._upsert_relation(request, granted_role,
                                                   current_user.user_id)
            await self.request_repo.update(request)
            await self._audit(
                request, 'accept', '通过组参与关系请求', current_user, request_meta,
                detail={
                    'granted_role': granted_role.value,
                    'relation_id': str(relation.id.value),
                })
        return (await self._to_out_many([request]))[0]

    @requires_permission('collaboration:group:read')
    async def reject(self, request_id: GroupRelationRequestId,
                     current_user: CurrentUser, scope: GroupScope,
                     request_meta: RequestMeta | None = None) -> GroupRelationRequestOut:
        async with self.in_transaction():
            request = await self._load(request_id)
            await self._expire_if_stale(request)
            self._require_approver(scope, request, current_user)
            request.reject(current_user.user_id)
            await self.request_repo.update(request)
            await self._audit(
                request, 'reject', '拒绝组参与关系请求', current_user, request_meta)
        return (await self._to_out_many([request]))[0]

    # ---------------- 内部 ----------------

    async def _load(self, request_id: GroupRelationRequestId) -> GroupRelationRequest:
        request = await self.request_repo.get(request_id)
        if request is None:
            raise GroupRelationRequestNotFoundException('请求不存在或已删除')
        return request

    async def _load_involved(self, group_id: GroupId) -> list[GroupRelationRequest]:
        by_id = {
            request.id: request
            for request in [
                *await self.request_repo.get_by_source(group_id),
                *await self.request_repo.get_by_target(group_id),
            ]
        }
        return list(by_id.values())

    async def _expire_if_stale(self, request: GroupRelationRequest) -> bool:
        if not request.is_stale(self.config.expire_after):
            return False
        request.expire()
        await self.request_repo.update(request)
        return True

    @staticmethod
    def _sides_of(direction: GroupRelationRequestDirectionEnum,
                  source_group_id: GroupId,
                  target_group_id: GroupId) -> tuple[GroupId, GroupId]:
        """→ (发起侧, 审批侧)。INVITE = target 邀请 source；APPLY = source 申请加入 target。"""
        if direction is GroupRelationRequestDirectionEnum.INVITE:
            return target_group_id, source_group_id
        return source_group_id, target_group_id

    def _sides(self, request: GroupRelationRequest) -> tuple[GroupId, GroupId]:
        return self._sides_of(request.direction, request.source_group_id,
                              request.target_group_id)

    @staticmethod
    def _matches_view(request: GroupRelationRequest, group_id: GroupId,
                      view: GroupRelationRequestViewEnum) -> bool:
        initiator, approver = GroupRelationRequestApplicationService._sides_of(
            request.direction, request.source_group_id, request.target_group_id)
        match view:
            case GroupRelationRequestViewEnum.INBOX:
                return (
                    (group_id == approver
                     and request.status is GroupRelationRequestStatusEnum.PENDING)
                    or (group_id == initiator
                        and request.status is GroupRelationRequestStatusEnum.RETURNED)
                )
            case GroupRelationRequestViewEnum.OUTBOX:
                return group_id == initiator
            case GroupRelationRequestViewEnum.ALL:
                return True
        return False

    def _require_initiator(self, scope: GroupScope, request: GroupRelationRequest,
                           current_user: CurrentUser) -> None:
        initiator, _ = self._sides(request)
        self.access.require(scope, initiator,
                            GroupCapabilityEnum.GROUP_MANAGE_RELATIONS,
                            current_user=current_user)

    def _require_approver(self, scope: GroupScope, request: GroupRelationRequest,
                          current_user: CurrentUser) -> None:
        _, approver = self._sides(request)
        self.access.require(scope, approver,
                            GroupCapabilityEnum.GROUP_MANAGE_RELATIONS,
                            current_user=current_user)

    async def _upsert_relation(self, request: GroupRelationRequest,
                               granted_role: GroupRelationRoleEnum,
                               operator_id) -> GroupRelation:
        relation = await self.relation_repo.get_by_source_and_target(
            request.source_group_id, request.target_group_id, include_deleted=True)
        if relation is not None:
            relation.activate(granted_role, operator_id)
            return await self.relation_repo.update(relation)
        return await self.relation_repo.create(GroupRelation.create(
            source_group_id=request.source_group_id,
            target_group_id=request.target_group_id,
            role=granted_role,
            created_by=operator_id,
        ))

    async def _to_out_many(self, requests: list[GroupRelationRequest]
                           ) -> list[GroupRelationRequestOut]:
        if not requests:
            return []
        refs = await self.group_refs.build([
            *(request.source_group_id for request in requests),
            *(request.target_group_id for request in requests),
        ])
        users = await self.user_refs.build({request.created_by for request in requests})
        return [
            GroupRelationRequestOut.from_domain(
                request,
                source=refs.get(request.source_group_id),
                target=refs.get(request.target_group_id),
                requester=users.get(request.created_by),
            )
            for request in requests
        ]

    async def _audit(self, request: GroupRelationRequest, action: str, summary: str,
                     current_user: CurrentUser, request_meta: RequestMeta | None,
                     detail: dict[str, Any] | None = None) -> None:
        await self.audit_log_writer.write(
            resource='group_relation_request',
            action=action,
            summary=summary,
            current_user=current_user,
            request_meta=request_meta,
            target_type='group_relation_request',
            target_id=str(request.id.value),
            detail={
                'source_group_id': str(request.source_group_id.value),
                'target_group_id': str(request.target_group_id.value),
                'direction': request.direction.value,
                'status': request.status.value,
                'proposed_role': request.proposed_role.value,
                **(detail or {}),
            },
        )
