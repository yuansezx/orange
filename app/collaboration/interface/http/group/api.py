"""协作组路由。"""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.collaboration.application.group.dto import (
    TransferGroupOwnerIn,
    UpdateGroupAccessPolicyIn,
    UpdateGroupIn,
)
from app.collaboration.application.group.services import GroupApplicationService
from app.collaboration.application.group_member.services import (
    GroupMemberApplicationService,
)
from app.collaboration.application.group_resource.services import (
    GroupResourceApplicationService,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.collaboration.interface.dependences import (
    get_group_app_service,
    get_group_member_app_service,
    get_group_resource_app_service,
)
from app.collaboration.interface.http.dependencies import get_current_user
from app.collaboration.interface.http.group.schemas import (
    CreateGroupReq,
    GetAdminGroupsReq,
    GetGroupsReq,
    GroupResp,
    HardDeleteGroupsReq,
    RestoreGroupsReq,
    TransferGroupOwnerReq,
    UpdateAccessPolicyReq,
    UpdateGroupReq,
)
from app.collaboration.interface.http.group_member.schemas import GroupMemberListResp
from app.collaboration.interface.http.group_resource.schemas import (
    GroupResourceSummaryResp,
)
from app.contracts.iam import CurrentUser
from app.core.application.dto import RequestMeta
from app.core.interface.http.dependencies import get_request_meta
from app.core.utils.schemas import PageResult

group_router = APIRouter(prefix='/groups', tags=['协作组'])


@group_router.post('', response_model=GroupResp,
                   status_code=status.HTTP_201_CREATED, summary='创建协作组')
async def create_group(
    body: CreateGroupReq,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> GroupResp:
    data = await app_service.create_group(body, current_user, request_meta)
    return GroupResp(**data.model_dump())


@group_router.get('', response_model=PageResult[GroupResp], summary='我可见的协作组')
async def list_groups(
    filters: Annotated[GetGroupsReq, Query()],
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> PageResult[GroupResp]:
    page = await app_service.get_groups(filters, current_user)
    return PageResult[GroupResp](
        page=page.page,
        page_size=page.page_size,
        total=page.total,
        data=[GroupResp(**item.model_dump()) for item in (page.data or [])],
    )


@group_router.get('/{group_id}', response_model=GroupResp, summary='协作组详情')
async def get_group(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> GroupResp:
    data = await app_service.get_group(GroupId(group_id), current_user)
    return GroupResp(**data.model_dump())


@group_router.put('/{group_id}', response_model=GroupResp, summary='更新协作组')
async def update_group(
    group_id: UUID,
    body: UpdateGroupReq,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> GroupResp:
    data = UpdateGroupIn(id=GroupId(group_id), **body.model_dump(exclude_unset=True))
    updated = await app_service.update_group(data, current_user, request_meta)
    return GroupResp(**updated.model_dump())


@group_router.put('/{group_id}/access-policy', response_model=GroupResp,
                  summary='更新协作组发现与加入设置（群主）')
async def update_group_access_policy(
    group_id: UUID,
    body: UpdateAccessPolicyReq,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> GroupResp:
    data = UpdateGroupAccessPolicyIn(id=GroupId(group_id), **body.model_dump())
    updated = await app_service.update_access_policy(data, current_user, request_meta)
    return GroupResp(**updated.model_dump())


@group_router.post('/{group_id}/archive', response_model=GroupResp, summary='归档协作组')
async def archive_group(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> GroupResp:
    data = await app_service.archive_group(
        GroupId(group_id), current_user, request_meta)
    return GroupResp(**data.model_dump())


@group_router.post('/{group_id}/unarchive', response_model=GroupResp,
                   summary='取消归档协作组')
async def unarchive_group(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> GroupResp:
    data = await app_service.unarchive_group(
        GroupId(group_id), current_user, request_meta)
    return GroupResp(**data.model_dump())


@group_router.post('/{group_id}/transfer-owner', response_model=GroupResp,
                   summary='转让协作组群主')
async def transfer_group_owner(
    group_id: UUID,
    body: TransferGroupOwnerReq,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> GroupResp:
    data = TransferGroupOwnerIn(group_id=GroupId(group_id), **body.model_dump())
    updated = await app_service.transfer_group_owner(data, current_user, request_meta)
    return GroupResp(**updated.model_dump())


@group_router.delete('/{group_id}', status_code=status.HTTP_204_NO_CONTENT,
                     summary='解散协作组（软删）')
async def dissolve_group(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> None:
    await app_service.dissolve_group(GroupId(group_id), current_user, request_meta)


# ---------------- 管理侧（含回收站） ----------------

admin_group_router = APIRouter(prefix='/admin/groups', tags=['协作组管理'])


@admin_group_router.get('', response_model=PageResult[GroupResp],
                        summary='协作组列表（管理侧，含回收站）')
async def list_admin_groups(
    filters: Annotated[GetAdminGroupsReq, Query()],
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> PageResult[GroupResp]:
    page = await app_service.get_admin_groups(filters, current_user)
    return PageResult[GroupResp](
        page=page.page,
        page_size=page.page_size,
        total=page.total,
        data=[GroupResp(**item.model_dump()) for item in (page.data or [])],
    )


@admin_group_router.get('/{group_id}', response_model=GroupResp,
                        summary='协作组详情（管理侧，含已解散）')
async def get_admin_group(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> GroupResp:
    data = await app_service.get_admin_group(GroupId(group_id), current_user)
    return GroupResp(**data.model_dump())


@admin_group_router.get('/{group_id}/members',
                        response_model=GroupMemberListResp,
                        summary='协作组成员（管理侧，含已解散）')
async def get_admin_group_members(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupMemberApplicationService = Depends(
        get_group_member_app_service),
) -> GroupMemberListResp:
    data = await app_service.get_admin_members(
        GroupId(group_id), current_user)
    return GroupMemberListResp(**data.model_dump())


@admin_group_router.get('/{group_id}/resources/summary',
                        response_model=GroupResourceSummaryResp,
                        summary='组内资源按模块统计（管理侧）')
async def get_admin_group_resource_summary(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    app_service: GroupResourceApplicationService = Depends(
        get_group_resource_app_service),
) -> GroupResourceSummaryResp:
    data = await app_service.get_admin_group_resource_summary(
        GroupId(group_id), current_user)
    return GroupResourceSummaryResp(**data.model_dump())


@admin_group_router.post('/restore', status_code=status.HTTP_204_NO_CONTENT,
                         summary='批量恢复协作组')
async def restore_groups(
    body: RestoreGroupsReq,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> None:
    await app_service.restore_groups(body.group_ids, current_user, request_meta)


@admin_group_router.post('/{group_id}/restore',
                         status_code=status.HTTP_204_NO_CONTENT,
                         summary='恢复协作组')
async def restore_group(
    group_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> None:
    await app_service.restore_groups([GroupId(group_id)], current_user, request_meta)


@admin_group_router.delete('/hard-delete',
                           status_code=status.HTTP_204_NO_CONTENT,
                           summary='批量彻底删除协作组（物理，仅限已解散）')
async def hard_delete_groups(
    body: HardDeleteGroupsReq,
    current_user: CurrentUser = Depends(get_current_user),
    request_meta: RequestMeta = Depends(get_request_meta),
    app_service: GroupApplicationService = Depends(get_group_app_service),
) -> None:
    await app_service.hard_delete_groups(
        body.group_ids, current_user, request_meta)
