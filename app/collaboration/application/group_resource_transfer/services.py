"""资源转移请求用例（一步审批）。

- 发起侧：资源当前归属组 manager+（`resource_transfer_initiate`）；
- 审批侧：目标组 manager+（`resource_transfer_approve`）；
- 通过只置请求状态并发 `GroupResourceTransferApproved`（at-least-once），
  **collaboration 不搬资源**：模块改自己的归属组后回调 `upsert_group_resource`，
  索引与引擎随之收敛；
- 同一资源同时只允许一条活跃请求（`active_key` 唯一兜底）。
"""
from collections.abc import Iterable
from typing import Any
from uuid import UUID

from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.common.enums import UserTypeEnum
from app.collaboration.application.common.ports import AuditLogWriterPort
from app.collaboration.application.common.services import (
    GroupAccessService,
    OperatorContextService,
)
from app.collaboration.application.group_resource.exceptions import (
    GroupResourceNotFoundException,
)
from app.collaboration.application.group_resource_transfer.dto import (
    DecideGroupResourceTransferIn,
    GetGroupResourceTransferRequestsIn,
    GroupResourceTransferOut,
    InitiateGroupResourceTransferIn,
)
from app.collaboration.application.group_resource_transfer.enums import (
    GroupResourceTransferActionEnum,
    GroupResourceTransferViewEnum,
)
from app.collaboration.application.group_resource_transfer.exceptions import (
    GroupResourceTransferInvalidatedException,
    GroupResourceTransferNotFoundException,
)
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.repositories import GroupRepository
from app.collaboration.domain.group_resource.entities import GroupResource
from app.collaboration.domain.group_resource.repositories import GroupResourceRepository
from app.collaboration.domain.group_resource_transfer.entities import (
    GroupResourceTransfer,
)
from app.collaboration.domain.group_resource_transfer.enums import (
    GroupResourceTransferStatusEnum,
)
from app.collaboration.domain.group_resource_transfer.events import (
    GroupResourceTransferApproved,
)
from app.collaboration.domain.group_resource_transfer.exceptions import (
    InvalidGroupResourceTransferException,
    InvalidGroupResourceTransferStateException,
)
from app.collaboration.domain.group_resource_transfer.repositories import (
    GroupResourceTransferRepository,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupResourceTransferId,
)
from app.core.application.dto import RequestMeta
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType
from app.core.exceptions import UniqueConstraintException


class GroupResourceTransferApplicationService:

    def __init__(self, *, in_transaction: InTransactionType,
                 resource_repo: GroupResourceRepository,
                 transfer_repo: GroupResourceTransferRepository,
                 group_repo: GroupRepository,
                 access: GroupAccessService,
                 event_bus: EventBus,
                 operator_context: OperatorContextService,
                 audit_log_writer: AuditLogWriterPort) -> None:
        self.in_transaction = in_transaction
        self.resource_repo = resource_repo
        self.transfer_repo = transfer_repo
        self.group_repo = group_repo
        self.access = access
        self.event_bus = event_bus
        self.operator_context = operator_context
        self.audit_log_writer = audit_log_writer

    async def initiate_transfer(
            self, data: InitiateGroupResourceTransferIn
    ) -> GroupResourceTransferOut:
        operator = await self.operator_context.build(data.operator)
        try:
            async with self.in_transaction():
                resource = await self._load_resource(
                    data.module_code, data.resource_type, data.resource_id)
                source = await self.access.load(resource.group_id)
                source.ensure_transferable()
                await self.access.require(
                    operator, resource.group_id,
                    GroupCapabilityEnum.RESOURCE_TRANSFER_INITIATE)

                if data.target_group_id == resource.group_id.value:
                    raise InvalidGroupResourceTransferException(
                        '目标组不能是当前归属组')
                target = await self.group_repo.get(GroupId(data.target_group_id))
                if target is None:
                    raise InvalidGroupResourceTransferException(
                        '目标组不存在或已解散')
                target.ensure_transferable()

                active = await self.transfer_repo.get_by_resource(
                    resource.module_code, resource.resource_type,
                    resource.resource_id,
                    status=GroupResourceTransferStatusEnum.PENDING)
                if active:
                    raise InvalidGroupResourceTransferException(
                        '该资源已有待处理的转移请求')

                request = await self.transfer_repo.create(
                    GroupResourceTransfer.create(
                        module_code=resource.module_code,
                        resource_type=resource.resource_type,
                        resource_id=resource.resource_id,
                        source_group_id=resource.group_id,
                        target_group_id=target.id,
                        description=data.description,
                        created_by=operator.user_id,
                    ))
                await self._audit(
                    request, 'initiate', '发起资源转移请求',
                    operator, data.request_meta)
        except UniqueConstraintException as exc:
            raise InvalidGroupResourceTransferException(
                '该资源已有待处理的转移请求') from exc
        return GroupResourceTransferOut.from_domain(request)

    async def decide_transfer(
            self, data: DecideGroupResourceTransferIn) -> GroupResourceTransferOut:
        match data.action:
            case GroupResourceTransferActionEnum.ACCEPT:
                return await self._accept(data)
            case GroupResourceTransferActionEnum.REJECT:
                return await self._reject(data)
            case GroupResourceTransferActionEnum.CANCEL:
                return await self._cancel(data)
        raise InvalidGroupResourceTransferException(
            f'不支持的转移操作：{data.action.value}')

    async def get_requests(
            self, data: GetGroupResourceTransferRequestsIn
    ) -> list[GroupResourceTransferOut]:
        operator = await self.operator_context.build(data.operator)
        is_super_admin = operator.user_type is UserTypeEnum.SUPER_ADMIN
        approvable = (None if is_super_admin
                      else self._group_ids(await self.access.list_group_ids(
                          operator.user_id,
                          GroupCapabilityEnum.RESOURCE_TRANSFER_APPROVE)))
        initiable = (None if is_super_admin
                     else self._group_ids(await self.access.list_group_ids(
                         operator.user_id,
                         GroupCapabilityEnum.RESOURCE_TRANSFER_INITIATE)))

        match data.view:
            case GroupResourceTransferViewEnum.INBOX:
                requests = await self.transfer_repo.get_by_target_groups(
                    approvable, module_code=data.module_code,
                    status=GroupResourceTransferStatusEnum.PENDING)
            case GroupResourceTransferViewEnum.OUTBOX:
                requests = await self.transfer_repo.get_by_source_groups(
                    initiable, module_code=data.module_code)
            case _:
                requests = list({
                    request.id: request
                    for request in [
                        *await self.transfer_repo.get_by_target_groups(
                            approvable, module_code=data.module_code,
                            status=GroupResourceTransferStatusEnum.PENDING),
                        *await self.transfer_repo.get_by_source_groups(
                            initiable, module_code=data.module_code),
                    ]
                }.values())
        requests.sort(key=lambda request: request.created_at, reverse=True)
        return [GroupResourceTransferOut.from_domain(request)
                for request in requests]

    # ---------------- 决策 ----------------

    async def _accept(self, data: DecideGroupResourceTransferIn
                      ) -> GroupResourceTransferOut:
        operator = await self.operator_context.build(data.operator)
        invalidated: str | None = None
        async with self.in_transaction():
            request = await self._load(data.request_id)
            await self.access.require(
                operator, request.target_group_id,
                GroupCapabilityEnum.RESOURCE_TRANSFER_APPROVE)
            if not request.is_active:
                raise InvalidGroupResourceTransferStateException(
                    f'当前状态 {request.status.value} 不允许审批')

            resource = await self.resource_repo.get_by_ref(
                request.module_code, request.resource_type, request.resource_id)
            target = await self.group_repo.get(request.target_group_id)
            if resource is None or resource.is_deleted:
                invalidated = '资源已删除'
            elif resource.group_id != request.source_group_id:
                invalidated = '资源已不在源组'
            elif target is None or target.is_deleted or target.is_archived:
                invalidated = '目标组不可转移'

            if invalidated is not None:
                request.invalidate(invalidated, operator.user_id)
                await self.transfer_repo.update(request)
                await self._audit(
                    request, 'invalidate', '资源转移请求失效',
                    operator, data.request_meta)
            else:
                request.accept(operator.user_id)
                await self.transfer_repo.update(request)
                await self.event_bus.publish(GroupResourceTransferApproved(
                    request_id=request.id.value,
                    module_code=request.module_code,
                    resource_type=request.resource_type,
                    resource_id=request.resource_id,
                    source_group_id=request.source_group_id.value,
                    target_group_id=request.target_group_id.value,
                    operator_id=operator.user_id,
                ))
                await self._audit(
                    request, 'accept', '通过资源转移请求',
                    operator, data.request_meta)
        if invalidated is not None:
            raise GroupResourceTransferInvalidatedException(invalidated)
        return GroupResourceTransferOut.from_domain(request)

    async def _reject(self, data: DecideGroupResourceTransferIn
                      ) -> GroupResourceTransferOut:
        operator = await self.operator_context.build(data.operator)
        async with self.in_transaction():
            request = await self._load(data.request_id)
            await self.access.require(
                operator, request.target_group_id,
                GroupCapabilityEnum.RESOURCE_TRANSFER_APPROVE)
            request.reject(operator.user_id)
            await self.transfer_repo.update(request)
            await self._audit(
                request, 'reject', '拒绝资源转移请求',
                operator, data.request_meta,
                detail={'reason': data.reason})
        return GroupResourceTransferOut.from_domain(request)

    async def _cancel(self, data: DecideGroupResourceTransferIn
                      ) -> GroupResourceTransferOut:
        operator = await self.operator_context.build(data.operator)
        async with self.in_transaction():
            request = await self._load(data.request_id)
            await self.access.require(
                operator, request.source_group_id,
                GroupCapabilityEnum.RESOURCE_TRANSFER_INITIATE)
            request.cancel(operator.user_id)
            await self.transfer_repo.update(request)
            await self._audit(
                request, 'cancel', '撤销资源转移请求',
                operator, data.request_meta,
                detail={'reason': data.reason})
        return GroupResourceTransferOut.from_domain(request)

    # ---------------- 内部 ----------------

    async def _load(self, request_id: GroupResourceTransferId
                    ) -> GroupResourceTransfer:
        request = await self.transfer_repo.get(request_id)
        if request is None:
            raise GroupResourceTransferNotFoundException('转移请求不存在')
        return request

    async def _load_resource(self, module_code: str, resource_type: str,
                             resource_id) -> GroupResource:
        resource = await self.resource_repo.get_by_ref(
            module_code, resource_type, resource_id)
        if resource is None:
            raise GroupResourceNotFoundException('资源不存在或已移除')
        return resource

    @staticmethod
    def _group_ids(group_ids: Iterable[UUID]) -> list[GroupId]:
        return [GroupId(group_id) for group_id in group_ids]

    async def _audit(self, request: GroupResourceTransfer, action: str,
                     summary: str, current_user: CurrentUser,
                     request_meta: RequestMeta | None,
                     detail: dict[str, Any] | None = None) -> None:
        await self.audit_log_writer.write(
            resource='group_resource_transfer',
            action=action,
            summary=summary,
            current_user=current_user,
            request_meta=request_meta,
            target_type='group_resource_transfer',
            target_id=str(request.id.value),
            detail={
                'resource_ref': request.resource_ref_key,
                'source_group_id': str(request.source_group_id.value),
                'target_group_id': str(request.target_group_id.value),
                'status': request.status.value,
                **(detail or {}),
            },
        )
