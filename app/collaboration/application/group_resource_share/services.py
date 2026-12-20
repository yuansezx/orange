"""资源共享用例。

- 共享是**本体可见**（引擎 `viewer_user` / `viewer_group`）：只读、不传递；
- 只有归属组 manager / owner 可共享；共享给组时目标组不能已归档 / 已解散；
- 事务内只写共享事实 + at-least-once 事件，投影 handler 重写 `viewer_*` 边；
- 入口在模块资源页，模块经公开 Python API 调用。
"""
from typing import Any

from app.collaboration.application.common.ports import AuditLogWriterPort
from app.collaboration.application.common.services import (
    GroupAccessService,
    OperatorContextService,
    UserRefService,
)
from app.collaboration.application.group_resource.exceptions import (
    GroupResourceNotFoundException,
)
from app.collaboration.application.group_resource_share.dto import (
    GetGroupResourceSharesIn,
    GroupResourceShareOut,
    ShareGroupResourceIn,
    UnshareGroupResourceIn,
)
from app.collaboration.application.group_resource_share.exceptions import (
    GroupResourceShareConflictException,
    GroupResourceShareNotFoundException,
    InvalidGroupResourceShareTargetException,
)
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.repositories import GroupRepository
from app.collaboration.domain.group_resource.entities import GroupResource
from app.collaboration.domain.group_resource.repositories import GroupResourceRepository
from app.collaboration.domain.group_resource_share.entities import GroupResourceShare
from app.collaboration.domain.group_resource_share.enums import (
    ResourceShareTargetKindEnum,
)
from app.collaboration.domain.group_resource_share.events import (
    GroupResourceShareChanged,
)
from app.collaboration.domain.group_resource_share.repositories import (
    GroupResourceShareRepository,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import CurrentUser, UserId
from app.core.application.dto import RequestMeta
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType
from app.core.exceptions import UniqueConstraintException


class GroupResourceShareApplicationService:

    def __init__(self, *, in_transaction: InTransactionType,
                 resource_repo: GroupResourceRepository,
                 share_repo: GroupResourceShareRepository,
                 group_repo: GroupRepository,
                 access: GroupAccessService,
                 event_bus: EventBus,
                 operator_context: OperatorContextService,
                 user_refs: UserRefService,
                 audit_log_writer: AuditLogWriterPort) -> None:
        self.in_transaction = in_transaction
        self.resource_repo = resource_repo
        self.share_repo = share_repo
        self.group_repo = group_repo
        self.access = access
        self.event_bus = event_bus
        self.operator_context = operator_context
        self.user_refs = user_refs
        self.audit_log_writer = audit_log_writer

    async def share_resource(
            self, data: ShareGroupResourceIn) -> GroupResourceShareOut:
        operator = await self.operator_context.build(data.operator)
        try:
            async with self.in_transaction():
                resource = await self._load_resource(
                    data.module_code, data.resource_type, data.resource_id)
                await self.access.require(
                    operator, resource.group_id, self._capability(data.target_kind))
                await self._ensure_target(resource, data.target_kind, data.target_id)

                existing = await self.share_repo.get_by_target(
                    resource.module_code, resource.resource_type,
                    resource.resource_id,
                    data.target_kind, data.target_id, include_deleted=True)
                if existing is not None:
                    existing.revive(operator.user_id)
                    share = await self.share_repo.update(existing)
                else:
                    share = await self.share_repo.create(GroupResourceShare.create(
                        module_code=resource.module_code,
                        resource_type=resource.resource_type,
                        resource_id=resource.resource_id,
                        target_kind=data.target_kind,
                        target_id=data.target_id,
                        created_by=operator.user_id,
                    ))
                await self.event_bus.publish(GroupResourceShareChanged(
                    module_code=share.module_code,
                    resource_type=share.resource_type,
                    resource_id=share.resource_id,
                ))
                await self._audit(
                    share, 'share', '共享资源', operator, data.request_meta,
                    resource_name=data.resource_name)
        except UniqueConstraintException as exc:
            # 并发创建同一共享：另一事务已写入，读当前事实返回
            existing = await self.share_repo.get_by_target(
                data.module_code, data.resource_type, data.resource_id,
                data.target_kind, data.target_id)
            if existing is not None:
                return GroupResourceShareOut.from_domain(existing)
            raise GroupResourceShareConflictException('共享记录冲突，请重试') from exc
        return GroupResourceShareOut.from_domain(share)

    async def unshare_resource(
            self, data: UnshareGroupResourceIn) -> None:
        operator = await self.operator_context.build(data.operator)
        async with self.in_transaction():
            share = await self.share_repo.get(data.share_id)
            if share is None:
                raise GroupResourceShareNotFoundException('共享记录不存在或已撤销')
            resource = await self._load_resource(
                share.module_code, share.resource_type, share.resource_id)
            await self.access.require(
                operator, resource.group_id, self._capability(share.target_kind))
            share.revoke(operator.user_id)
            await self.share_repo.update(share)
            await self.event_bus.publish(GroupResourceShareChanged(
                module_code=share.module_code,
                resource_type=share.resource_type,
                resource_id=share.resource_id,
            ))
            await self._audit(
                share, 'unshare', '撤销资源分享', operator, data.request_meta,
                resource_name=data.resource_name)

    async def get_resource_shares(
            self, data: GetGroupResourceSharesIn) -> list[GroupResourceShareOut]:
        operator = await self.operator_context.build(data.operator)
        resource = await self._load_resource(
            data.module_code, data.resource_type, data.resource_id)
        await self.access.require(
            operator, resource.group_id, GroupCapabilityEnum.RESOURCE_MANAGE_ANY)
        shares = await self.share_repo.get_by_resource(
            resource.module_code, resource.resource_type, resource.resource_id)
        return [GroupResourceShareOut.from_domain(share) for share in shares]

    # ---------------- 内部 ----------------

    async def _load_resource(self, module_code: str, resource_type: str,
                             resource_id) -> GroupResource:
        resource = await self.resource_repo.get_by_ref(
            module_code, resource_type, resource_id)
        if resource is None:
            raise GroupResourceNotFoundException('资源不存在或已移除')
        return resource

    @staticmethod
    def _capability(target_kind: ResourceShareTargetKindEnum
                    ) -> GroupCapabilityEnum:
        if target_kind is ResourceShareTargetKindEnum.GROUP:
            return GroupCapabilityEnum.RESOURCE_SHARE_GROUP
        return GroupCapabilityEnum.RESOURCE_SHARE

    async def _ensure_target(self, resource: GroupResource,
                             target_kind: ResourceShareTargetKindEnum,
                             target_id) -> None:
        if target_kind is ResourceShareTargetKindEnum.USER:
            target_user_id = UserId(target_id)
            refs = await self.user_refs.build([target_user_id])
            if target_user_id not in refs:
                raise InvalidGroupResourceShareTargetException('共享目标用户不存在')
            return
        if target_id == resource.group_id.value:
            raise InvalidGroupResourceShareTargetException('不能共享给归属组自己')
        target = await self.group_repo.get(GroupId(target_id))
        if target is None:
            raise InvalidGroupResourceShareTargetException('共享目标组不存在或已解散')
        target.ensure_accepts_inbound_share()

    async def _audit(self, share: GroupResourceShare, action: str, summary: str,
                     current_user: CurrentUser,
                     request_meta: RequestMeta | None,
                     detail: dict[str, Any] | None = None,
                     resource_name: str | None = None) -> None:
        await self.audit_log_writer.write(
            resource='group_resource',
            action=action,
            summary=summary,
            current_user=current_user,
            request_meta=request_meta,
            target_type='group_resource',
            target_id=f'{share.module_code}/{share.resource_type}/{share.resource_id}',
            target_name=resource_name,
            detail={
                'share_id': str(share.id.value),
                'target_kind': share.target_kind.value,
                'target_id': str(share.target_id),
                **(detail or {}),
            },
        )
