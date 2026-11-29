"""协作组成员 HTTP schema。"""
from pydantic import BaseModel

from app.collaboration.application.group_member.dto import (
    AddGroupMemberIn,
    GroupMemberListOut,
    GroupMemberOut,
)
from app.collaboration.domain.shared.enums import GroupRelationRoleEnum


class AddGroupMemberReq(AddGroupMemberIn):
    """添加组成员。"""


class ChangeGroupMemberRoleReq(BaseModel):
    role: GroupRelationRoleEnum


class GroupMemberResp(GroupMemberOut):
    """组成员响应。"""


class GroupMemberListResp(GroupMemberListOut):
    """组成员列表（owner 独立展示）。"""
