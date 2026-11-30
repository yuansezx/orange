"""组资源一览 HTTP schema。"""
from app.collaboration.application.group_resource.dto import (
    GetGroupResourcesIn,
    GroupResourceOut,
)


class GetGroupResourcesReq(GetGroupResourcesIn):
    """组内资源一览查询。"""


class GroupResourceResp(GroupResourceOut):
    """组资源引用响应。"""
