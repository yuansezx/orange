"""组资源索引用例。

- 写：模块经公开 Python API 在**自己的业务事务内** upsert / 软删；
  一次调用同时写薄索引与引擎关系（visibility 只进引擎，索引不存）。
- 读：组内治理视图（manager/owner）分页列出，用于组详情「资源一览」与解散前判断。

平台不反向调用业务模块；索引只有类型化引用，权威记录仍在模块。
"""
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType
from app.core.utils.schemas import PageResult
from app.collaboration.application.common.decorators import requires_permission
from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.common.services import (
    GroupAccessService,
    UserRefService,
)
from app.collaboration.application.group_resource.dto import (
    GetGroupResourcesIn,
    GroupResourceOut,
    GroupResourceSummaryItem,
    GroupResourceSummaryOut,
    RemoveGroupResourceIn,
    UpsertGroupResourceIn,
)
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group_resource.entities import GroupResource
from app.collaboration.domain.group_resource.events import (
    GroupResourceChanged,
    GroupResourceRemoved,
)
from app.collaboration.domain.group_resource.repositories import GroupResourceRepository
from app.collaboration.domain.shared.value_objects import GroupId


class GroupResourceApplicationService:

    def __init__(self, *, in_transaction: InTransactionType,
                 resource_repo: GroupResourceRepository,
                 access: GroupAccessService,
                 event_bus: EventBus,
                 user_refs: UserRefService) -> None:
        self.in_transaction = in_transaction
        self.resource_repo = resource_repo
        self.access = access
        self.event_bus = event_bus
        self.user_refs = user_refs

    # ---------------- 模块写入（公开 Python API） ----------------

    async def upsert_resource(self, data: UpsertGroupResourceIn) -> GroupResourceOut:
        """按 `(module_code, resource_type, resource_id)` 幂等 upsert。

        资源转移组 / 恢复 / 修改 visibility 后再次调用即可同步引擎关系；
        索引只存类型化引用，visibility 只写引擎，不进薄索引。
        """
        async with self.in_transaction():
            await self.access.load(data.group_id)
            existing = await self.resource_repo.get_by_ref(
                data.module_code, data.resource_type, data.resource_id,
                include_deleted=True)
            previous_group_id = existing.group_id.value if existing is not None else None
            previous_created_by = existing.created_by if existing is not None else None
            if existing is not None:
                existing.sync(
                    group_id=data.group_id, operator_id=data.created_by)
                resource = await self.resource_repo.update(existing)
            else:
                resource = await self.resource_repo.create(GroupResource.create(
                    group_id=data.group_id,
                    module_code=data.module_code,
                    resource_type=data.resource_type,
                    resource_id=data.resource_id,
                    resource_created_at=data.resource_created_at,
                    created_by=data.created_by,
                ))
            await self.event_bus.publish(GroupResourceChanged(
                module_code=resource.module_code,
                resource_type=resource.resource_type,
                resource_id=resource.resource_id,
                revision=resource.updated_at or resource.created_at,
                visibility=data.visibility,
                previous_group_id=previous_group_id,
                previous_created_by=previous_created_by,
            ))
        return GroupResourceOut.from_domain(resource)

    async def remove_resource(self, data: RemoveGroupResourceIn) -> None:
        """模块软删资源后同步索引与引擎关系；找不到即幂等返回。"""
        async with self.in_transaction():
            existing = await self.resource_repo.get_by_ref(
                data.module_code, data.resource_type, data.resource_id)
            if existing is not None:
                existing.remove(data.operator_id)
                await self.resource_repo.update(existing)
            await self.event_bus.publish(GroupResourceRemoved(
                module_code=data.module_code,
                resource_type=data.resource_type,
                resource_id=data.resource_id,
            ))

    # ---------------- HTTP 读（组内治理视图） ----------------

    @requires_permission('collaboration:group:read')
    async def get_group_resources(self, group_id: GroupId,
                                  data: GetGroupResourcesIn,
                                  current_user: CurrentUser) -> PageResult[GroupResourceOut]:
        group = await self.access.load(group_id)
        # 治理读：manager/owner 可见组内全部资源（含他人的 self）；普通成员走模块自己的视图
        await self.access.require(
            current_user, group.id, GroupCapabilityEnum.RESOURCE_MANAGE_ANY)
        page = await self.resource_repo.search_by_group(
            group.id, page=data.page, page_size=data.page_size,
            module_code=data.module_code)
        resources = page.data or []
        creators = await self.user_refs.build(
            {resource.created_by for resource in resources})
        return PageResult(
            page=page.page,
            page_size=page.page_size,
            total=page.total,
            data=[
                GroupResourceOut.from_domain(
                    resource, creator=creators.get(resource.created_by))
                for resource in resources
            ],
        )

    @requires_permission('collaboration:group:read')
    async def get_group_resource_summary(self, group_id: GroupId,
                                         current_user: CurrentUser
                                         ) -> GroupResourceSummaryOut:
        """组资源按模块计数：collaboration 不持有内容，前端只展示汇总。"""
        group = await self.access.load(group_id)
        await self.access.require(
            current_user, group.id, GroupCapabilityEnum.RESOURCE_MANAGE_ANY)
        counts = await self.resource_repo.count_by_module(group.id)
        modules = [
            GroupResourceSummaryItem(module_code=module_code, count=count)
            for module_code, count in sorted(counts.items())
        ]
        return GroupResourceSummaryOut(
            total=sum(item.count for item in modules),
            modules=modules,
        )
