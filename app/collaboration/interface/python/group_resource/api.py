"""组资源索引 / 共享 / 转移公开 Python API。

其他模块只从自己的 infrastructure adapter 调用；写操作应在调用方业务事务内完成
（同库时与资源行原子提交）。平台从不反向读取模块数据。
"""
from collections.abc import Awaitable, Callable
from typing import cast

from app.collaboration.application.common.dto import OperatorIn
from app.collaboration.application.group_resource.dto import (
    RemoveGroupResourceIn,
    UpsertGroupResourceIn,
)
from app.collaboration.application.group_resource_share.dto import (
    GetGroupResourceSharesIn,
    GroupResourceShareOut,
    ShareGroupResourceIn,
    UnshareGroupResourceIn,
)
from app.collaboration.application.group_resource_transfer.dto import (
    DecideGroupResourceTransferIn,
    GetGroupResourceTransferRequestsIn,
    GroupResourceTransferOut,
    InitiateGroupResourceTransferIn,
)
from app.collaboration.domain.group_resource_transfer.events import (
    GroupResourceTransferApproved,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupResourceTransferId,
)
from app.collaboration.interface.dependences import (
    get_group_resource_app_service,
    get_group_resource_share_app_service,
    get_group_resource_transfer_app_service,
)
from app.collaboration.interface.python.group_resource.schemas import (
    DecideResourceTransferReq,
    InitiateResourceTransferReq,
    ListResourceSharesReq,
    ListResourceTransferRequestsReq,
    OperatorReq,
    RemoveGroupResourceReq,
    ResourceShareResp,
    ResourceTransferApprovedResp,
    ResourceTransferResp,
    ShareResourceReq,
    UnshareResourceReq,
    UpsertGroupResourceReq,
)
from app.core import get_event_bus
from app.core.domain.event_bus import EventHandler
from app.core.domain.events import BaseEvent


def _operator(req: OperatorReq) -> OperatorIn:
    return OperatorIn(
        user_id=req.user_id,
        auth_method=req.auth_method,
        api_key_id=req.api_key_id,
    )


async def upsert_group_resource(req: UpsertGroupResourceReq) -> None:
    """创建 / 更新资源引用；转移组、恢复、visibility 变更都走这里。"""
    await get_group_resource_app_service().upsert_resource(UpsertGroupResourceIn(
        group_id=req.group_id,
        module_code=req.module_code,
        resource_type=req.resource_type,
        resource_id=req.resource_id,
        created_by=req.created_by,
        resource_created_at=req.resource_created_at,
        visibility=req.visibility,
    ))


async def remove_group_resource(req: RemoveGroupResourceReq) -> None:
    """资源软删后移除引用（幂等）；同时撤销共享、作废待处理转移请求。"""
    await get_group_resource_app_service().remove_resource(
        RemoveGroupResourceIn(**req.model_dump()))


# ---------------- 共享 ----------------

async def share_resource(req: ShareResourceReq) -> ResourceShareResp:
    """共享资源给用户 / 组；共享给组按目标组 `direct_view` 只读展开。"""
    share = await get_group_resource_share_app_service().share_resource(
        ShareGroupResourceIn(
            module_code=req.module_code,
            resource_type=req.resource_type,
            resource_id=req.resource_id,
            target_kind=req.target_kind,
            target_id=req.target_id,
            operator=_operator(req.operator),
            resource_name=req.resource_name,
            request_meta=req.request_meta,
        ))
    return _to_share_resp(share)


async def unshare_resource(req: UnshareResourceReq) -> None:
    await get_group_resource_share_app_service().unshare_resource(
        UnshareGroupResourceIn(
            share_id=req.share_id,
            operator=_operator(req.operator),
            resource_name=req.resource_name,
            request_meta=req.request_meta,
        ))


async def list_resource_shares(req: ListResourceSharesReq) -> list[ResourceShareResp]:
    shares = await get_group_resource_share_app_service().get_resource_shares(
        GetGroupResourceSharesIn(
            module_code=req.module_code,
            resource_type=req.resource_type,
            resource_id=req.resource_id,
            operator=_operator(req.operator),
        ))
    return [_to_share_resp(share) for share in shares]


def _to_share_resp(share: GroupResourceShareOut) -> ResourceShareResp:
    return ResourceShareResp(**share.model_dump())


# ---------------- 资源转移请求 ----------------

async def initiate_resource_transfer(
        req: InitiateResourceTransferReq) -> ResourceTransferResp:
    request = await get_group_resource_transfer_app_service().initiate_transfer(
        InitiateGroupResourceTransferIn(
            module_code=req.module_code,
            resource_type=req.resource_type,
            resource_id=req.resource_id,
            target_group_id=req.target_group_id,
            description=req.description,
            operator=_operator(req.operator),
            request_meta=req.request_meta,
        ))
    return _to_transfer_resp(request)


async def decide_resource_transfer(
        req: DecideResourceTransferReq) -> ResourceTransferResp:
    request = await get_group_resource_transfer_app_service().decide_transfer(
        DecideGroupResourceTransferIn(
            request_id=req.request_id,
            action=req.action,
            reason=req.reason,
            operator=_operator(req.operator),
            request_meta=req.request_meta,
        ))
    return _to_transfer_resp(request)


async def list_resource_transfer_requests(
        req: ListResourceTransferRequestsReq) -> list[ResourceTransferResp]:
    requests = await get_group_resource_transfer_app_service().get_requests(
        GetGroupResourceTransferRequestsIn(
            module_code=req.module_code,
            view=req.view,
            operator=_operator(req.operator),
        ))
    return [_to_transfer_resp(request) for request in requests]


def _to_transfer_resp(request: GroupResourceTransferOut) -> ResourceTransferResp:
    return ResourceTransferResp(**request.model_dump())


# ---------------- 转移通过事件订阅（资源模块搬移用） ----------------

ResourceTransferApprovedCallback = Callable[
    [ResourceTransferApprovedResp], Awaitable[None]]


class _ResourceTransferApprovedCallbackHandler(EventHandler):

    def __init__(self, callback: ResourceTransferApprovedCallback) -> None:
        self._callback = callback

    async def handle(self, event: BaseEvent) -> None:
        approved = cast(GroupResourceTransferApproved, event)
        await self._callback(ResourceTransferApprovedResp(
            request_id=GroupResourceTransferId(approved.request_id),
            module_code=approved.module_code,
            resource_type=approved.resource_type,
            resource_id=approved.resource_id,
            source_group_id=GroupId(approved.source_group_id),
            target_group_id=GroupId(approved.target_group_id),
            operator_id=approved.operator_id,
        ))


def register_resource_transfer_approved_listener(
        callback: ResourceTransferApprovedCallback) -> None:
    """订阅「资源转移已通过」，模块据此改自己的归属组并回调 upsert。

    投递为 at-least-once（relay），回调须幂等；参数是公开 schema（裸值），
    事件类型不跨模块。回调是系统维护路径，不检查操作人的模块功能权限——
    审批时的组能力已在 collaboration 侧校验。
    """
    get_event_bus().subscribe(
        GroupResourceTransferApproved,
        _ResourceTransferApprovedCallbackHandler(callback))
