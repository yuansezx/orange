"""协作组发现（精简信息）与入组申请路由。

路由声明顺序：`discover_router` 必须在 `group_router` 之前 include——
`/groups/discover` 是静态段，否则会被 `GET /groups/{group_id}` 捕获。
"""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.collaboration.application.group_join_request.services import (
    GroupJoinRequestApplicationService,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupJoinRequestId,
)
from app.collaboration.interface.dependences import (
    get_group_join_request_app_service,
)
from app.collaboration.interface.http.dependencies import get_current_user
from app.collaboration.interface.http.group_join_request.schemas import (
    DiscoverGroupsReq,
    GetJoinRequestsReq,
    GroupJoinRequestResp,
    GroupPreviewResp,
    JoinGroupReq,
    JoinGroupResp,
)
from app.contracts.iam import CurrentUser
from app.core.application.dto import RequestMeta
from app.core.interface.http.dependencies import get_request_meta
from app.core.utils.schemas import PageResult

discover_router = APIRouter(prefix='/groups', tags=['协作组发现'])

join_request_router = APIRouter(prefix='/groups', tags=['协作组入组申请'])


# ---------------- 发现（公开精简信息） ----------------

@discover_router.get('/discover', response_model=PageResult[GroupPreviewResp],
                     summary='发现协作组（可搜索，空关键词浏览全部）')
async def discover_groups(
    filters: Annotated[DiscoverGroupsReq, Query()],
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupJoinRequestApplicationService = Depends(
        get_group_join_request_app_service),
) -> PageResult[GroupPreviewResp]:
    page = await app_service.discover_groups(filters, current_user)
    return PageResult[GroupPreviewResp](
        page=page.page,
        page_size=page.page_size,
        total=page.total,
        data=[GroupPreviewResp(**item.model_dump()) for item in (page.data or [])],
    )


@discover_router.get('/{group_id}/preview', response_model=GroupPreviewResp,
                     summary='协作组公开精简信息')
async def get_group_preview(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupJoinRequestApplicationService = Depends(
        get_group_join_request_app_service),
) -> GroupPreviewResp:
    data = await app_service.get_group_preview(GroupId(group_id), current_user)
    return GroupPreviewResp(**data.model_dump())


# ---------------- 加入 / 审批 ----------------

@join_request_router.get('/join-requests/mine',
                         response_model=list[GroupJoinRequestResp],
                         summary='我的入组申请')
async def list_my_join_requests(
    filters: Annotated[GetJoinRequestsReq, Query()],
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupJoinRequestApplicationService = Depends(
        get_group_join_request_app_service),
) -> list[GroupJoinRequestResp]:
    data = await app_service.list_my_join_requests(filters, current_user)
    return [GroupJoinRequestResp(**item.model_dump()) for item in data]


@join_request_router.post('/{group_id}/join', response_model=JoinGroupResp,
                          summary='加入协作组（直接加入 / 提交申请）')
async def join_group(
    group_id: UUID,
    body: JoinGroupReq,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupJoinRequestApplicationService = Depends(
        get_group_join_request_app_service),
) -> JoinGroupResp:
    data = await app_service.join_group(
        GroupId(group_id), body, current_user, request_meta)
    return JoinGroupResp(**data.model_dump())


@join_request_router.get('/{group_id}/join-requests',
                         response_model=list[GroupJoinRequestResp],
                         summary='入组申请列表（管理员）')
async def list_group_join_requests(
    group_id: UUID,
    filters: Annotated[GetJoinRequestsReq, Query()],
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupJoinRequestApplicationService = Depends(
        get_group_join_request_app_service),
) -> list[GroupJoinRequestResp]:
    data = await app_service.list_group_join_requests(
        GroupId(group_id), filters, current_user)
    return [GroupJoinRequestResp(**item.model_dump()) for item in data]


@join_request_router.post('/{group_id}/join-requests/{request_id}/approve',
                          response_model=GroupJoinRequestResp,
                          summary='通过入组申请')
async def approve_join_request(
    group_id: UUID,
    request_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupJoinRequestApplicationService = Depends(
        get_group_join_request_app_service),
) -> GroupJoinRequestResp:
    data = await app_service.approve_join_request(
        GroupId(group_id), GroupJoinRequestId(request_id),
        current_user, request_meta)
    return GroupJoinRequestResp(**data.model_dump())


@join_request_router.post('/{group_id}/join-requests/{request_id}/reject',
                          response_model=GroupJoinRequestResp,
                          summary='拒绝入组申请')
async def reject_join_request(
    group_id: UUID,
    request_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupJoinRequestApplicationService = Depends(
        get_group_join_request_app_service),
) -> GroupJoinRequestResp:
    data = await app_service.reject_join_request(
        GroupId(group_id), GroupJoinRequestId(request_id),
        current_user, request_meta)
    return GroupJoinRequestResp(**data.model_dump())


@join_request_router.post('/{group_id}/join-requests/{request_id}/cancel',
                          response_model=GroupJoinRequestResp,
                          summary='取消自己的入组申请')
async def cancel_join_request(
    group_id: UUID,
    request_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupJoinRequestApplicationService = Depends(
        get_group_join_request_app_service),
) -> GroupJoinRequestResp:
    data = await app_service.cancel_join_request(
        GroupId(group_id), GroupJoinRequestId(request_id), current_user)
    return GroupJoinRequestResp(**data.model_dump())
