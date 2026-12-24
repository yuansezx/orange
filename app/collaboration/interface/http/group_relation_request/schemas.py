"""协作组参与关系请求 HTTP schema。"""
from app.collaboration.application.group_relation_request.dto import (
    AcceptGroupRelationRequestIn,
    ChangeGroupRelationRequestIn,
    CreateGroupRelationRequestIn,
    GroupRelationRequestOut,
    ReturnGroupRelationRequestIn,
)


class CreateGroupRelationRequestReq(CreateGroupRelationRequestIn):
    """发起参与关系请求。"""


class ChangeGroupRelationRequestReq(ChangeGroupRelationRequestIn):
    """发起侧修改材料。"""


class ReturnGroupRelationRequestReq(ReturnGroupRelationRequestIn):
    """审批侧退回修改。"""


class AcceptGroupRelationRequestReq(AcceptGroupRelationRequestIn):
    """审批通过；granted_role 为空沿用 proposed_role。"""


class GroupRelationRequestResp(GroupRelationRequestOut):
    """参与关系请求响应。"""
