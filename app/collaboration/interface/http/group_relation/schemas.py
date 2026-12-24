"""协作组参与关系 HTTP schema。"""
from pydantic import BaseModel

from app.collaboration.application.group_relation.dto import (
    AddGroupRelationIn,
    GroupRelationOut,
)
from app.collaboration.domain.shared.enums import GroupRelationRoleEnum


class AddGroupRelationReq(AddGroupRelationIn):
    """直接添加参与关系。"""


class ChangeGroupRelationRoleReq(BaseModel):
    role: GroupRelationRoleEnum


class GroupRelationResp(GroupRelationOut):
    """参与关系响应。"""
