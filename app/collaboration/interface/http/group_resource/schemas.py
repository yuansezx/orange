"""组资源一览 HTTP schema。"""
from app.collaboration.application.group_resource.dto import (
    GetGroupResourcesIn,
    GroupResourceOut,
    GroupResourceSummaryOut,
)


class GetGroupResourcesReq(GetGroupResourcesIn):
    """组内资源一览查询。"""


class GroupResourceResp(GroupResourceOut):
    """组资源引用响应。"""


class GroupResourceSummaryResp(GroupResourceSummaryOut):
    """组资源按模块统计响应。"""
