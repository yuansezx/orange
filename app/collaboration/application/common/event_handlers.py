"""应用层事件订阅者：授权引擎投影。

订阅领域事件，按当前 DB 事实收敛引擎：
- relay 重试 / 乱序不会把已删除的成员 / 关系加回来；
- 多个事件最终都会收敛到当前 DB 状态。
异常向上抛给 relay，触发 at-least-once 重试。
"""
from app.collaboration.application.common.ports import GroupAuthzPort
from app.collaboration.domain.group.events import (
    GroupDissolved,
    GroupHardDeleted,
    GroupOwnerChanged,
    GroupRestored,
)
from app.collaboration.domain.group.repositories import GroupRepository
from app.collaboration.domain.group_member.events import GroupMemberChanged
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.group_relation.events import GroupRelationChanged
from app.collaboration.domain.group_relation.repositories import GroupRelationRepository
from app.collaboration.domain.group_resource.events import (
    GroupResourceChanged,
    GroupResourceRemoved,
)
from app.collaboration.domain.group_resource.repositories import (
    GroupResourceRepository,
)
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
from app.contracts.iam import UserId
from app.core.domain.event_bus import EventHandler
from app.core.domain.events import BaseEvent

GROUP_AUTHZ_EVENTS: tuple[type[BaseEvent], ...] = (
    GroupOwnerChanged,
    GroupMemberChanged,
    GroupRelationChanged,
    GroupResourceChanged,
    GroupResourceRemoved,
    GroupResourceShareChanged,
    GroupDissolved,
    GroupRestored,
    GroupHardDeleted,
)


class GroupAuthzProjectionHandler(EventHandler):

    def __init__(self, authz: GroupAuthzPort,
                 group_repo: GroupRepository,
                 member_repo: GroupMemberRepository,
                 relation_repo: GroupRelationRepository,
                 resource_repo: GroupResourceRepository,
                 share_repo: GroupResourceShareRepository) -> None:
        self._authz = authz
        self._group_repo = group_repo
        self._member_repo = member_repo
        self._relation_repo = relation_repo
        self._resource_repo = resource_repo
        self._share_repo = share_repo

    async def handle(self, event: BaseEvent) -> None:
        if isinstance(event, GroupOwnerChanged):
            await self._project_owner(event)
        elif isinstance(event, GroupMemberChanged):
            await self._project_member(event)
        elif isinstance(event, GroupRelationChanged):
            await self._project_relation(event)
        elif isinstance(event, GroupResourceChanged):
            await self._project_resource(event)
        elif isinstance(event, GroupResourceRemoved):
            await self._project_resource_removed(event)
        elif isinstance(event, GroupResourceShareChanged):
            await self._project_resource_shares(event)
        elif isinstance(event, GroupDissolved):
            await self._project_group_dissolved(event)
        elif isinstance(event, GroupRestored):
            await self._project_group_restored(event)
        elif isinstance(event, GroupHardDeleted):
            await self._project_group_hard_deleted(event)
        else:
            raise RuntimeError(
                f'未知的 collaboration 授权事件：{type(event).__qualname__}')

    async def _project_owner(self, event: GroupOwnerChanged) -> None:
        group_id = GroupId(event.group_id)
        group = await self._group_repo.get(group_id, include_deleted=True)
        if group is None or group.is_deleted:
            await self._authz.delete_group(group_id)
            return
        await self._authz.set_group_owner(
            group.id, group.owner_kind, group.owner_id)

    async def _project_member(self, event: GroupMemberChanged) -> None:
        group_id = GroupId(event.group_id)
        member = await self._member_repo.get_by_group_and_user(
            group_id, event.user_id, include_deleted=True)
        role = None if member is None or member.is_deleted else member.role
        await self._authz.set_group_member(group_id, event.user_id, role)

    async def _project_relation(self, event: GroupRelationChanged) -> None:
        source_group_id = GroupId(event.source_group_id)
        target_group_id = GroupId(event.target_group_id)
        relation = await self._relation_repo.get_by_source_and_target(
            source_group_id, target_group_id, include_deleted=True)
        role = None if relation is None or relation.is_deleted else relation.role
        await self._authz.set_group_relation(
            source_group_id, target_group_id, role)

    async def _project_resource(self, event: GroupResourceChanged) -> None:
        resource = await self._resource_repo.get_by_ref(
            event.module_code, event.resource_type, event.resource_id,
            include_deleted=True)
        if resource is None or resource.is_deleted:
            await self._remove_resource(event)
            return
        current_revision = resource.updated_at or resource.created_at
        if current_revision > event.revision:
            # 索引行已被更晚的写更新；那次写的事件会投影最新状态
            return
        await self._authz.sync_group_resource(
            group_id=resource.group_id,
            previous_group_id=(GroupId(event.previous_group_id)
                               if event.previous_group_id is not None else None),
            module_code=resource.module_code,
            resource_type=resource.resource_type,
            resource_id=resource.resource_id,
            created_by=resource.created_by,
            previous_created_by=event.previous_created_by,
            visibility=event.visibility,
        )

    async def _project_resource_removed(
            self, event: GroupResourceRemoved) -> None:
        resource = await self._resource_repo.get_by_ref(
            event.module_code, event.resource_type, event.resource_id,
            include_deleted=True)
        if resource is not None and not resource.is_deleted:
            # 资源已被重新登记；后续 changed 事件会处理
            return
        await self._remove_resource(event)

    async def _project_resource_shares(
            self, event: GroupResourceShareChanged) -> None:
        resource = await self._resource_repo.get_by_ref(
            event.module_code, event.resource_type, event.resource_id,
            include_deleted=True)
        if resource is None or resource.is_deleted:
            # 资源已移除：移除事件会清掉全部关系，迟到的共享事件不再复活
            return
        shares = await self._share_repo.get_by_resource(
            event.module_code, event.resource_type, event.resource_id)
        await self._authz.sync_resource_shares(
            module_code=event.module_code,
            resource_type=event.resource_type,
            resource_id=event.resource_id,
            user_ids={UserId(share.target_id) for share in shares
                      if share.target_kind is ResourceShareTargetKindEnum.USER},
            group_ids={GroupId(share.target_id) for share in shares
                       if share.target_kind is ResourceShareTargetKindEnum.GROUP},
        )

    async def _project_group_dissolved(self, event: GroupDissolved) -> None:
        group_id = GroupId(event.group_id)
        group = await self._group_repo.get(group_id, include_deleted=True)
        if group is not None and not group.is_deleted:
            return
        await self._authz.delete_group(group_id)

    async def _project_group_restored(self, event: GroupRestored) -> None:
        """按当前 DB 事实重放该组的关系。

        解散时引擎删的是「组作为 resource / subject」的边，即 owner、成员、参与关系；
        资源归属与共享边不随解散删除，故这里不重放资源（由资源自身事件收敛）。
        已删成员 / 关系一律写成 None，顺带清掉迟到事件留下的旧边。
        """
        group = await self._group_repo.get(
            GroupId(event.group_id), include_deleted=True)
        if group is None or group.is_deleted:
            return
        await self._authz.set_group_owner(
            group.id, group.owner_kind, group.owner_id)

        members = await self._member_repo.get_by_group_id(
            group.id, include_deleted=True)
        for member in members:
            role = None if member.is_deleted else member.role
            await self._authz.set_group_member(
                group.id, member.user_id, role)

        relations = {
            relation.id: relation
            for relation in [
                *await self._relation_repo.get_by_source(
                    group.id, include_deleted=True),
                *await self._relation_repo.get_by_target(
                    group.id, include_deleted=True),
            ]
        }
        for relation in relations.values():
            role = None if relation.is_deleted else relation.role
            await self._authz.set_group_relation(
                relation.source_group_id,
                relation.target_group_id,
                role)

    async def _project_group_hard_deleted(
            self, event: GroupHardDeleted) -> None:
        """组行已物理删除：幂等清理该组在引擎中的全部引用（含 resource 边）。"""
        await self._authz.delete_group(
            GroupId(event.group_id), purge_resources=True)

    async def _remove_resource(self, event: BaseEvent) -> None:
        await self._authz.remove_group_resource(
            module_code=event.module_code,
            resource_type=event.resource_type,
            resource_id=event.resource_id,
        )
