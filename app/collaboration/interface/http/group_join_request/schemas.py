"""协作组发现 / 入组申请 HTTP schema。"""
from app.collaboration.application.group_join_request.dto import (
    DiscoverGroupsIn,
    GetJoinRequestsIn,
    GroupJoinRequestOut,
    GroupPreviewOut,
    JoinGroupIn,
    JoinGroupOut,
)


class DiscoverGroupsReq(DiscoverGroupsIn):
    """发现协作组查询参数。"""


class GroupPreviewResp(GroupPreviewOut):
    """组公开精简信息响应。"""


class JoinGroupReq(JoinGroupIn):
    """申请 / 直接加入协作组请求。"""


class GetJoinRequestsReq(GetJoinRequestsIn):
    """入组申请列表查询（不传 status = 全部）。"""


class GroupJoinRequestResp(GroupJoinRequestOut):
    """入组申请响应。"""


class JoinGroupResp(JoinGroupOut):
    """加入协作组结果响应。"""
