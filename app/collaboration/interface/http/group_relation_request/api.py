"""协作组参与关系请求路由。"""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.core.application.dto import RequestMeta
from app.core.interface.http.dependencies import get_request_meta
from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.group_relation_request.enums import (
    GroupRelationRequestViewEnum,
)
from app.collaboration.application.group_relation_request.services import (
    GroupRelationRequestApplicationService,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupRelationRequestId,
    GroupScope,
)
from app.collaboration.interface.dependences import (
    get_group_relation_request_app_service,
)
from app.collaboration.interface.http.dependencies import get_current_user, get_group_scope
from app.collaboration.interface.http.group_relation_request.schemas import (
    AcceptGroupRelationRequestReq,
    ChangeGroupRelationRequestReq,
    CreateGroupRelationRequestReq,
    GroupRelationRequestResp,
    ReturnGroupRelationRequestReq,
)

group_relation_request_router = APIRouter(tags=['协作组参与关系请求'])


@group_relation_request_router.get(
    '/groups/{group_id}/relation-requests',
    response_model=list[GroupRelationRequestResp],
    summary='按组查看参与关系请求（inbox / outbox / all）',
)
async def get_requests(
    group_id: UUID,
    view: GroupRelationRequestViewEnum = Query(GroupRelationRequestViewEnum.INBOX),
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    app_service: GroupRelationRequestApplicationService = Depends(
        get_group_relation_request_app_service),
) -> list[GroupRelationRequestResp]:
    data = await app_service.get_requests(
        GroupId(group_id), view, current_user, scope)
    return [GroupRelationRequestResp(**item.model_dump()) for item in data]


@group_relation_request_router.post(
    '/relation-requests', response_model=GroupRelationRequestResp,
    status_code=status.HTTP_201_CREATED, summary='发起参与关系请求')
async def create_request(
    body: CreateGroupRelationRequestReq,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationRequestApplicationService = Depends(
        get_group_relation_request_app_service),
) -> GroupRelationRequestResp:
    data = await app_service.create_request(body, current_user, scope, request_meta)
    return GroupRelationRequestResp(**data.model_dump())


@group_relation_request_router.get(
    '/relation-requests/{request_id}', response_model=GroupRelationRequestResp,
    summary='参与关系请求详情')
async def get_request(
    request_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    app_service: GroupRelationRequestApplicationService = Depends(
        get_group_relation_request_app_service),
) -> GroupRelationRequestResp:
    data = await app_service.get_request(
        GroupRelationRequestId(request_id), current_user, scope)
    return GroupRelationRequestResp(**data.model_dump())


@group_relation_request_router.put(
    '/relation-requests/{request_id}/material', response_model=GroupRelationRequestResp,
    summary='发起侧修改材料')
async def change_material(
    request_id: UUID,
    body: ChangeGroupRelationRequestReq,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationRequestApplicationService = Depends(
        get_group_relation_request_app_service),
) -> GroupRelationRequestResp:
    data = await app_service.change_material(
        GroupRelationRequestId(request_id), body, current_user, scope, request_meta)
    return GroupRelationRequestResp(**data.model_dump())


@group_relation_request_router.post(
    '/relation-requests/{request_id}/resubmit', response_model=GroupRelationRequestResp,
    summary='退回后重新提交')
async def resubmit(
    request_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationRequestApplicationService = Depends(
        get_group_relation_request_app_service),
) -> GroupRelationRequestResp:
    data = await app_service.resubmit(
        GroupRelationRequestId(request_id), current_user, scope, request_meta)
    return GroupRelationRequestResp(**data.model_dump())


@group_relation_request_router.post(
    '/relation-requests/{request_id}/cancel', response_model=GroupRelationRequestResp,
    summary='发起侧撤销请求')
async def cancel(
    request_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationRequestApplicationService = Depends(
        get_group_relation_request_app_service),
) -> GroupRelationRequestResp:
    data = await app_service.cancel(
        GroupRelationRequestId(request_id), current_user, scope, request_meta)
    return GroupRelationRequestResp(**data.model_dump())


@group_relation_request_router.post(
    '/relation-requests/{request_id}/return', response_model=GroupRelationRequestResp,
    summary='审批侧退回修改')
async def return_for_changes(
    request_id: UUID,
    body: ReturnGroupRelationRequestReq,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationRequestApplicationService = Depends(
        get_group_relation_request_app_service),
) -> GroupRelationRequestResp:
    data = await app_service.return_for_changes(
        GroupRelationRequestId(request_id), body, current_user, scope, request_meta)
    return GroupRelationRequestResp(**data.model_dump())


@group_relation_request_router.post(
    '/relation-requests/{request_id}/accept', response_model=GroupRelationRequestResp,
    summary='审批通过')
async def accept(
    request_id: UUID,
    body: AcceptGroupRelationRequestReq,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationRequestApplicationService = Depends(
        get_group_relation_request_app_service),
) -> GroupRelationRequestResp:
    data = await app_service.accept(
        GroupRelationRequestId(request_id), body, current_user, scope, request_meta)
    return GroupRelationRequestResp(**data.model_dump())


@group_relation_request_router.post(
    '/relation-requests/{request_id}/reject', response_model=GroupRelationRequestResp,
    summary='拒绝请求')
async def reject(
    request_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationRequestApplicationService = Depends(
        get_group_relation_request_app_service),
) -> GroupRelationRequestResp:
    data = await app_service.reject(
        GroupRelationRequestId(request_id), current_user, scope, request_meta)
    return GroupRelationRequestResp(**data.model_dump())


@group_relation_request_router.delete(
    '/relation-requests/{request_id}', status_code=status.HTTP_204_NO_CONTENT,
    summary='删除已撤销的请求（软删）')
async def delete(
    request_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationRequestApplicationService = Depends(
        get_group_relation_request_app_service),
) -> None:
    await app_service.delete(
        GroupRelationRequestId(request_id), current_user, scope, request_meta)
