"""组资源一览路由（组内治理视图，manager/owner）。"""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.utils.schemas import PageResult
from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.group_resource.dto import GetGroupResourcesIn
from app.collaboration.application.group_resource.services import (
    GroupResourceApplicationService,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.collaboration.interface.dependences import get_group_resource_app_service
from app.collaboration.interface.http.dependencies import get_current_user
from app.collaboration.interface.http.group_resource.schemas import (
    GetGroupResourcesReq,
    GroupResourceResp,
    GroupResourceSummaryResp,
)

group_resource_router = APIRouter(prefix='/groups', tags=['协作组资源'])


@group_resource_router.get(
    '/{group_id}/resources/summary', response_model=GroupResourceSummaryResp,
    summary='组内资源按模块统计',
)
async def get_group_resource_summary(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupResourceApplicationService = Depends(
        get_group_resource_app_service),
) -> GroupResourceSummaryResp:
    data = await app_service.get_group_resource_summary(
        GroupId(group_id), current_user)
    return GroupResourceSummaryResp(**data.model_dump())


@group_resource_router.get(
    '/{group_id}/resources', response_model=PageResult[GroupResourceResp],
    summary='组内资源一览',
)
async def list_group_resources(
    group_id: UUID,
    filters: Annotated[GetGroupResourcesReq, Query()],
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupResourceApplicationService = Depends(
        get_group_resource_app_service),
) -> PageResult[GroupResourceResp]:
    data = await app_service.get_group_resources(
        GroupId(group_id), GetGroupResourcesIn(**filters.model_dump()), current_user)
    return PageResult[GroupResourceResp](
        page=data.page,
        page_size=data.page_size,
        total=data.total,
        data=[GroupResourceResp(**item.model_dump()) for item in (data.data or [])],
    )
