"""协作组成员路由。"""
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.core.application.dto import RequestMeta
from app.core.interface.http.dependencies import get_request_meta
from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.group_member.dto import ChangeGroupMemberRoleIn
from app.collaboration.application.group_member.services import (
    GroupMemberApplicationService,
)
from app.collaboration.domain.shared.value_objects import GroupId, GroupScope
from app.collaboration.interface.dependences import get_group_member_app_service
from app.collaboration.interface.http.dependencies import get_current_user, get_group_scope
from app.collaboration.interface.http.group_member.schemas import (
    AddGroupMemberReq,
    ChangeGroupMemberRoleReq,
    GroupMemberListResp,
    GroupMemberResp,
)

group_member_router = APIRouter(prefix='/groups', tags=['协作组成员'])


@group_member_router.get('/{group_id}/members', response_model=GroupMemberListResp,
                         summary='组成员列表')
async def get_members(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    app_service: GroupMemberApplicationService = Depends(get_group_member_app_service),
) -> GroupMemberListResp:
    data = await app_service.get_members(GroupId(group_id), current_user, scope)
    return GroupMemberListResp(**data.model_dump())


@group_member_router.post('/{group_id}/members', response_model=GroupMemberResp,
                          status_code=status.HTTP_201_CREATED, summary='添加组成员')
async def add_member(
    group_id: UUID,
    body: AddGroupMemberReq,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupMemberApplicationService = Depends(get_group_member_app_service),
) -> GroupMemberResp:
    data = await app_service.add_member(
        GroupId(group_id), body, current_user, scope, request_meta)
    return GroupMemberResp(**data.model_dump())


@group_member_router.put('/{group_id}/members/{user_id}/role',
                         response_model=GroupMemberResp, summary='调整组成员角色')
async def change_member_role(
    group_id: UUID,
    user_id: UUID,
    body: ChangeGroupMemberRoleReq,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupMemberApplicationService = Depends(get_group_member_app_service),
) -> GroupMemberResp:
    data = ChangeGroupMemberRoleIn(user_id=user_id, role=body.role)
    member = await app_service.change_member_role(
        GroupId(group_id), data, current_user, scope, request_meta)
    return GroupMemberResp(**member.model_dump())


@group_member_router.delete('/{group_id}/members/{user_id}',
                            status_code=status.HTTP_204_NO_CONTENT, summary='移除组成员')
async def remove_member(
    group_id: UUID,
    user_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupMemberApplicationService = Depends(get_group_member_app_service),
) -> None:
    await app_service.remove_member(
        GroupId(group_id), user_id, current_user, scope, request_meta)


@group_member_router.post('/{group_id}/leave', status_code=status.HTTP_204_NO_CONTENT,
                          summary='退出协作组')
async def leave_group(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    scope: GroupScope = Depends(get_group_scope),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupMemberApplicationService = Depends(get_group_member_app_service),
) -> None:
    await app_service.leave_group(
        GroupId(group_id), current_user, scope, request_meta)
