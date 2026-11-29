"""协作组参与关系路由。"""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.core.application.dto import RequestMeta
from app.core.interface.http.dependencies import get_request_meta
from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.group_relation.dto import ChangeGroupRelationRoleIn
from app.collaboration.application.group_relation.enums import GroupRelationSideEnum
from app.collaboration.application.group_relation.services import (
    GroupRelationApplicationService,
)
from app.collaboration.domain.shared.value_objects import GroupId, GroupScope
from app.collaboration.interface.dependences import get_group_relation_app_service
from app.collaboration.interface.http.dependencies import get_current_user, get_group_scope
from app.collaboration.interface.http.group_relation.schemas import (
    AddGroupRelationReq,
    ChangeGroupRelationRoleReq,
    GroupRelationResp,
)

group_relation_router = APIRouter(prefix='/groups', tags=['协作组参与关系'])


@group_relation_router.get('/{group_id}/relations',
                           response_model=list[GroupRelationResp],
                           summary='参与关系列表')
async def get_relations(
    group_id: UUID,
    side: GroupRelationSideEnum = Query(..., description='outgoing / incoming'),
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    app_service: GroupRelationApplicationService = Depends(get_group_relation_app_service),
) -> list[GroupRelationResp]:
    data = await app_service.get_relations(
        GroupId(group_id), side, current_user, scope)
    return [GroupRelationResp(**item.model_dump()) for item in data]


@group_relation_router.post('/{group_id}/relations',
                            response_model=GroupRelationResp,
                            status_code=status.HTTP_201_CREATED,
                            summary='直接添加参与关系')
async def add_relation(
    group_id: UUID,
    body: AddGroupRelationReq,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationApplicationService = Depends(get_group_relation_app_service),
) -> GroupRelationResp:
    data = await app_service.add_relation(
        GroupId(group_id), body, current_user, scope, request_meta)
    return GroupRelationResp(**data.model_dump())


@group_relation_router.put('/{group_id}/relations/{target_group_id}/role',
                           response_model=GroupRelationResp,
                           summary='调整参与关系角色')
async def change_relation_role(
    group_id: UUID,
    target_group_id: UUID,
    body: ChangeGroupRelationRoleReq,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationApplicationService = Depends(get_group_relation_app_service),
) -> GroupRelationResp:
    data = ChangeGroupRelationRoleIn(role=body.role)
    relation = await app_service.change_relation_role(
        GroupId(group_id), GroupId(target_group_id), data,
        current_user, scope, request_meta)
    return GroupRelationResp(**relation.model_dump())


@group_relation_router.delete('/{group_id}/relations/{target_group_id}',
                              status_code=status.HTTP_204_NO_CONTENT,
                              summary='移除参与关系')
async def remove_relation(
    group_id: UUID,
    target_group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupRelationApplicationService = Depends(get_group_relation_app_service),
) -> None:
    await app_service.remove_relation(
        GroupId(group_id), GroupId(target_group_id),
        current_user, scope, request_meta)
