from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.collaboration.application.common.dto import UserRefOut
from app.collaboration.domain.group_resource.entities import GroupResource
from app.collaboration.domain.shared.enums import GroupVisibilityEnum
from app.collaboration.domain.shared.value_objects import GroupId, GroupResourceId
from app.contracts.iam import UserId


class UpsertGroupResourceIn(BaseModel):
    """模块写入 / 同步一条资源引用（跨模块调用，`created_by` 为资源创建人）。"""
    group_id: GroupId
    module_code: str
    resource_type: str
    resource_id: UUID
    created_by: UserId
    resource_created_at: datetime
    # 用户侧可见性只进引擎；薄索引不存
    visibility: GroupVisibilityEnum = GroupVisibilityEnum.SELF


class RemoveGroupResourceIn(BaseModel):
    """模块软删资源后同步索引；幂等。"""
    module_code: str
    resource_type: str
    resource_id: UUID
    operator_id: UserId | None = None


class GetGroupResourcesIn(BaseModel):
    module_code: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class GroupResourceOut(BaseModel):
    id: GroupResourceId
    group_id: GroupId
    module_code: str
    resource_type: str
    resource_id: UUID
    creator: UserRefOut | None = None
    resource_created_at: datetime
    created_at: datetime
    updated_at: datetime | None = None

    @classmethod
    def from_domain(cls, resource: GroupResource, *,
                    creator: UserRefOut | None = None) -> 'GroupResourceOut':
        return cls(
            id=resource.id,
            group_id=resource.group_id,
            module_code=resource.module_code,
            resource_type=resource.resource_type,
            resource_id=resource.resource_id,
            creator=creator,
            resource_created_at=resource.resource_created_at,
            created_at=resource.created_at,
            updated_at=resource.updated_at,
        )


class GroupResourceSummaryItem(BaseModel):
    module_code: str
    count: int


class GroupResourceSummaryOut(BaseModel):
    total: int
    modules: list[GroupResourceSummaryItem]
