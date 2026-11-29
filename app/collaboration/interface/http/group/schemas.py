"""协作组 HTTP schema。"""
from uuid import UUID

from pydantic import BaseModel

from app.collaboration.application.group.dto import (
    CreateGroupIn,
    GetGroupsIn,
    GroupOut,
)
from app.collaboration.domain.shared.enums import GroupOwnerKindEnum


class CreateGroupReq(CreateGroupIn):
    """创建协作组请求。"""


class UpdateGroupReq(BaseModel):
    """更新协作组请求——id 来自路径；用 exclude_unset 区分未传 / 显式 null。"""
    name: str | None = None
    description: str | None = None


class TransferGroupOwnerReq(BaseModel):
    owner_kind: GroupOwnerKindEnum
    owner_id: UUID


class GetGroupsReq(GetGroupsIn):
    """我可见的协作组列表查询。"""


class GroupResp(GroupOut):
    """协作组响应。"""
