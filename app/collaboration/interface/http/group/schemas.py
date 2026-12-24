"""协作组 HTTP schema。"""
from uuid import UUID

from pydantic import BaseModel, Field

from app.collaboration.application.group.dto import (
    CreateGroupIn,
    GetAdminGroupsIn,
    GetGroupsIn,
    GroupOut,
)
from app.collaboration.domain.shared.enums import (
    GroupJoinModeEnum,
    GroupOwnerKindEnum,
)
from app.collaboration.domain.shared.value_objects import GroupId


class CreateGroupReq(CreateGroupIn):
    """创建协作组请求。"""


class UpdateGroupReq(BaseModel):
    """更新协作组请求——id 来自路径；用 exclude_unset 区分未传 / 显式 null。"""
    name: str | None = None
    description: str | None = None


class UpdateAccessPolicyReq(BaseModel):
    """更新发现与加入设置（owner-only）。两轴正交。"""
    searchable: bool
    join_mode: GroupJoinModeEnum


class TransferGroupOwnerReq(BaseModel):
    owner_kind: GroupOwnerKindEnum
    owner_id: UUID


class GetGroupsReq(GetGroupsIn):
    """我可见的协作组列表查询。"""


class GetAdminGroupsReq(GetAdminGroupsIn):
    """管理侧协作组列表查询（含回收站）。"""


class RestoreGroupsReq(BaseModel):
    group_ids: list[GroupId] = Field(min_length=1)


class HardDeleteGroupsReq(BaseModel):
    group_ids: list[GroupId] = Field(min_length=1)


class GroupResp(GroupOut):
    """协作组响应。"""
