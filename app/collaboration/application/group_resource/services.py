"""组资源索引用例。

- 写：模块经公开 Python API 在**自己的业务事务内** upsert / 软删；
- 读：组内治理视图（manager/owner）分页列出，用于组详情「资源一览」与解散前判断。

平台不反向调用业务模块；索引只有引用 + 展示快照，权威记录仍在模块。
"""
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
    RemoveGroupResourceIn,
    UpsertGroupResourceIn,
)
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group_resource.entities import GroupResource
from app.collaboration.domain.group_resource.repositories import GroupResourceRepository
from app.collaboration.domain.shared.value_objects import GroupId, GroupScope


class GroupResourceApplicationService:

    def __init__(self, *, resource_repo: GroupResourceRepository,
                 access: GroupAccessService,
                 user_refs: UserRefService) -> None:
        self.resource_repo = resource_repo
        self.access = access
        self.user_refs = user_refs

    # ---------------- 模块写入（公开 Python API） ----------------

    async def upsert_resource(self, data: UpsertGroupResourceIn) -> GroupResourceOut:
        """按 `(module_code, resource_type, resource_id)` 幂等 upsert。

        资源改名 / 转移组后再次调用即可同步展示快照；之前软删过则复活。
        """
        await self.access.load(data.group_id)
        existing = await self.resource_repo.get_by_ref(
            data.module_code, data.resource_type, data.resource_id,
            include_deleted=True)
        if existing is not None:
            existing.sync(
                group_id=data.group_id, name=data.name,
                operator_id=data.created_by)
            resource = await self.resource_repo.update(existing)
        else:
            resource = await self.resource_repo.create(GroupResource.create(
                group_id=data.group_id,
                module_code=data.module_code,
                resource_type=data.resource_type,
                resource_id=data.resource_id,
                name=data.name,
                resource_created_at=data.resource_created_at,
                created_by=data.created_by,
            ))
        return GroupResourceOut.from_domain(resource)

    async def remove_resource(self, data: RemoveGroupResourceIn) -> None:
        """模块软删资源后同步索引；找不到即幂等返回。"""
        existing = await self.resource_repo.get_by_ref(
            data.module_code, data.resource_type, data.resource_id)
        if existing is None:
            return
        existing.remove(data.operator_id)
        await self.resource_repo.update(existing)

    # ---------------- HTTP 读（组内治理视图） ----------------

    @requires_permission('collaboration:group:read')
    async def get_group_resources(self, group_id: GroupId,
                                  data: GetGroupResourcesIn,
                                  current_user: CurrentUser,
                                  scope: GroupScope) -> PageResult[GroupResourceOut]:
        group = await self.access.load(group_id)
        # 治理读：manager/owner 可见组内全部资源（含他人的 self）；普通成员走模块自己的视图
        self.access.require(scope, group.id, GroupCapabilityEnum.RESOURCE_MANAGE_ANY,
                            current_user=current_user)
        page = await self.resource_repo.search_by_group(
            group.id, page=data.page, page_size=data.page_size,
            module_code=data.module_code, keyword=data.keyword)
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
