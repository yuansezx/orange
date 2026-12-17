"""组参与关系用例：列表 / 直接添加 / 改角色 / 移除。

直接添加与改角色需要**同时具备源、目标两组**的管理权限；不具备时走请求流程。
移除可由任一侧管理发起（target 移除 / source 退出）。
"""
from typing import Any

from app.collaboration.application.common.decorators import requires_permission
from app.collaboration.application.common.exceptions import (
    CollaborationPermissionDeniedException,
)
from app.collaboration.application.common.ports import AuditLogWriterPort
from app.collaboration.application.common.services import (
    GroupAccessService,
    GroupRefService,
)
from app.collaboration.application.group_relation.dto import (
    AddGroupRelationIn,
    ChangeGroupRelationRoleIn,
    GroupRelationOut,
)
from app.collaboration.application.group_relation.enums import GroupRelationSideEnum
from app.collaboration.application.group_relation.exceptions import (
    GroupRelationAlreadyExistsException,
    GroupRelationNotFoundException,
)
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group_relation.entities import GroupRelation
from app.collaboration.domain.group_relation.events import GroupRelationChanged
from app.collaboration.domain.group_relation.exceptions import InvalidGroupRelationException
from app.collaboration.domain.group_relation.repositories import GroupRelationRepository
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import CurrentUser
from app.core.application.dto import RequestMeta
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType
from app.core.exceptions import UniqueConstraintException


class GroupRelationApplicationService:
    """组参与关系管理。"""

    def __init__(self, *, in_transaction: InTransactionType,
                 relation_repo: GroupRelationRepository,
                 access: GroupAccessService,
                 event_bus: EventBus,
                 group_refs: GroupRefService,
                 audit_log_writer: AuditLogWriterPort) -> None:
        self.in_transaction = in_transaction
        self.relation_repo = relation_repo
        self.access = access
        self.event_bus = event_bus
        self.group_refs = group_refs
        self.audit_log_writer = audit_log_writer

    @requires_permission('collaboration:group:read')
    async def get_relations(self, group_id: GroupId, side: GroupRelationSideEnum,
                            current_user: CurrentUser) -> list[GroupRelationOut]:
        group = await self.access.load(group_id)
        await self.access.require(
            current_user, group.id, GroupCapabilityEnum.GROUP_VIEW)
        relations = (
            await self.relation_repo.get_by_source(group.id)
            if side is GroupRelationSideEnum.OUTGOING
            else await self.relation_repo.get_by_target(group.id)
        )
        refs = await self.group_refs.build([
            *(relation.source_group_id for relation in relations),
            *(relation.target_group_id for relation in relations),
        ])
        return [
            GroupRelationOut.from_domain(
                relation,
                source=refs.get(relation.source_group_id),
                target=refs.get(relation.target_group_id),
            )
            for relation in relations
        ]

    @requires_permission('collaboration:group:read')
    async def add_relation(self, source_group_id: GroupId,
                           data: AddGroupRelationIn, current_user: CurrentUser,
                           request_meta: RequestMeta | None = None) -> GroupRelationOut:
        if source_group_id == data.target_group_id:
            raise InvalidGroupRelationException('参与关系的 source 与 target 不能相同')
        async with self.in_transaction():
            source = await self.access.load(source_group_id)
            target = await self.access.load(data.target_group_id)
            await self._require_both_sides(current_user, source.id, target.id)

            existing = await self.relation_repo.get_by_source_and_target(
                source.id, target.id, include_deleted=True)
            if existing is not None and not existing.is_deleted:
                raise GroupRelationAlreadyExistsException('参与关系已存在')
            if existing is not None:
                existing.activate(data.role, current_user.user_id.value)
                relation = await self.relation_repo.update(existing)
            else:
                try:
                    relation = await self.relation_repo.create(GroupRelation.create(
                        source_group_id=source.id,
                        target_group_id=target.id,
                        role=data.role,
                        created_by=current_user.user_id.value,
                    ))
                except UniqueConstraintException as exc:
                    raise GroupRelationAlreadyExistsException('参与关系已存在') from exc
            await self.event_bus.publish(GroupRelationChanged(
                source_group_id=relation.source_group_id.value,
                target_group_id=relation.target_group_id.value))
            await self._audit(relation, 'add', '添加组参与关系', current_user,
                              request_meta)
        refs = await self.group_refs.build([relation.source_group_id,
                                            relation.target_group_id])
        return GroupRelationOut.from_domain(
            relation,
            source=refs.get(relation.source_group_id),
            target=refs.get(relation.target_group_id),
        )

    @requires_permission('collaboration:group:read')
    async def change_relation_role(self, source_group_id: GroupId,
                                   target_group_id: GroupId,
                                   data: ChangeGroupRelationRoleIn,
                                   current_user: CurrentUser,
                                   request_meta: RequestMeta | None = None
                                   ) -> GroupRelationOut:
        async with self.in_transaction():
            source = await self.access.load(source_group_id)
            target = await self.access.load(target_group_id)
            await self._require_both_sides(current_user, source.id, target.id)
            relation = await self.relation_repo.get_by_source_and_target(
                source.id, target.id)
            if relation is None:
                raise GroupRelationNotFoundException('参与关系不存在')
            before = relation.role
            relation.change_role(data.role, current_user.user_id.value)
            await self.relation_repo.update(relation)
            await self.event_bus.publish(GroupRelationChanged(
                source_group_id=relation.source_group_id.value,
                target_group_id=relation.target_group_id.value))
            await self._audit(
                relation, 'change_role', '调整组参与关系角色', current_user,
                request_meta,
                detail={'before': before.value, 'after': data.role.value})
        refs = await self.group_refs.build([relation.source_group_id,
                                            relation.target_group_id])
        return GroupRelationOut.from_domain(
            relation,
            source=refs.get(relation.source_group_id),
            target=refs.get(relation.target_group_id),
        )

    @requires_permission('collaboration:group:read')
    async def remove_relation(self, source_group_id: GroupId,
                              target_group_id: GroupId,
                              current_user: CurrentUser,
                              request_meta: RequestMeta | None = None) -> None:
        async with self.in_transaction():
            source = await self.access.load(source_group_id)
            target = await self.access.load(target_group_id)
            # target 可移除入向关系；source 可退出；两者任一侧管理即可
            await self.access.require_any(
                current_user, [source.id, target.id],
                GroupCapabilityEnum.GROUP_MANAGE_RELATIONS)
            relation = await self.relation_repo.get_by_source_and_target(
                source.id, target.id)
            if relation is None:
                raise GroupRelationNotFoundException('参与关系不存在')
            before = relation.role
            relation.delete(current_user.user_id.value)
            await self.relation_repo.update(relation)
            await self.event_bus.publish(GroupRelationChanged(
                source_group_id=relation.source_group_id.value,
                target_group_id=relation.target_group_id.value))
            await self._audit(
                relation, 'remove', '移除组参与关系', current_user, request_meta,
                detail={'role': before.value})

    async def _require_both_sides(self, current_user: CurrentUser,
                                  source_id: GroupId, target_id: GroupId) -> None:
        source_ok = await self.access.can(
            current_user, source_id, GroupCapabilityEnum.GROUP_MANAGE_RELATIONS)
        target_ok = await self.access.can(
            current_user, target_id, GroupCapabilityEnum.GROUP_MANAGE_RELATIONS)
        if not (source_ok and target_ok):
            raise CollaborationPermissionDeniedException(
                '直接管理参与关系需要同时具备两组的管理权限；否则请发起邀请 / 申请')

    async def _audit(self, relation: GroupRelation, action: str, summary: str,
                     current_user: CurrentUser, request_meta: RequestMeta | None,
                     detail: dict[str, Any] | None = None) -> None:
        await self.audit_log_writer.write(
            resource='group_relation',
            action=action,
            summary=summary,
            current_user=current_user,
            request_meta=request_meta,
            target_type='group_relation',
            target_id=str(relation.id.value),
            detail={
                'source_group_id': str(relation.source_group_id.value),
                'target_group_id': str(relation.target_group_id.value),
                'role': relation.role.value,
                **(detail or {}),
            },
        )
