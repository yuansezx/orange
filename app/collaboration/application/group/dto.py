from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.collaboration.application.common.dto import GroupOwnerOut
from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupSortFieldEnum
from app.collaboration.domain.shared.enums import (
    GroupJoinModeEnum,
    GroupOwnerKindEnum,
    GroupRoleEnum,
    GroupStatusEnum,
    SortOrderEnum,
)
from app.collaboration.domain.shared.value_objects import GroupId


class CreateGroupIn(BaseModel):
    name: str
    description: str | None = None


class UpdateGroupIn(BaseModel):
    """用 `model_fields_set` 区分「未传」与「显式传 null（清空描述）」。"""
    id: GroupId
    name: str | None = None
    description: str | None = None


class UpdateGroupAccessPolicyIn(BaseModel):
    """修改发现与加入设置（owner-only capability）。"""
    id: GroupId
    searchable: bool
    join_mode: GroupJoinModeEnum


class TransferGroupOwnerIn(BaseModel):
    group_id: GroupId
    owner_kind: GroupOwnerKindEnum
    owner_id: UUID


class GetGroupsIn(BaseModel):
    keyword: str | None = None
    status: GroupStatusEnum | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    sort_by: GroupSortFieldEnum = GroupSortFieldEnum.CREATED_AT
    order: SortOrderEnum = SortOrderEnum.DESC


class GetAdminGroupsIn(BaseModel):
    """管理侧组列表：不限可见范围；`deleted=True` 看回收站。"""
    keyword: str | None = None
    status: GroupStatusEnum | None = None
    owner_kind: GroupOwnerKindEnum | None = None
    owner_id: UUID | None = None
    deleted: bool = False
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    sort_by: GroupSortFieldEnum = GroupSortFieldEnum.CREATED_AT
    order: SortOrderEnum = SortOrderEnum.DESC


class GroupOut(BaseModel):
    id: GroupId
    name: str
    description: str | None = None
    owner: GroupOwnerOut
    status: GroupStatusEnum
    searchable: bool = False
    join_mode: GroupJoinModeEnum = GroupJoinModeEnum.DISABLED
    my_role: GroupRoleEnum | None = None
    created_at: datetime
    updated_at: datetime | None = None
    deleted_at: datetime | None = None

    @classmethod
    def from_domain(cls, group: Group, *, owner: GroupOwnerOut,
                    my_role: GroupRoleEnum | None = None) -> 'GroupOut':
        return cls(
            id=group.id,
            name=group.name,
            description=group.description,
            owner=owner,
            status=group.status,
            searchable=group.searchable,
            join_mode=group.join_mode,
            my_role=my_role,
            created_at=group.created_at,
            updated_at=group.updated_at,
            deleted_at=group.deleted_at,
        )
