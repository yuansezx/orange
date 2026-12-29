"""用户偏好自助路由（哑 KV，仅当前登录用户本人可读写）。"""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.iam.application.preference.services import UserPreferenceApplicationService
from app.iam.domain.current_user.entities import CurrentUser
from app.iam.interface.dependences import get_preference_app_service
from app.iam.interface.http.dependencies import get_current_user
from app.iam.interface.http.preference.schemas import (
    DeletePreferencesReq,
    GetPreferencesReq,
    PreferenceResp,
    SetPreferenceReq,
)

self_preference_router = APIRouter(prefix='/users/me/preferences', tags=['我的偏好'])


@self_preference_router.get('', response_model=list[PreferenceResp], summary='我的偏好列表',
                            description='可选按 `client` / `namespace` 过滤；只返回显式设置的覆盖值。')
async def list_my_preferences(
    filters: Annotated[GetPreferencesReq, Query()],
    current_user: CurrentUser = Depends(get_current_user),
    app_service: UserPreferenceApplicationService = Depends(get_preference_app_service),
) -> list[PreferenceResp]:
    items = await app_service.list_mine(current_user, filters)
    return [PreferenceResp(**item.model_dump()) for item in items]


@self_preference_router.put('', response_model=PreferenceResp, summary='设置我的偏好',
                            description='按 (client, namespace, key) upsert（last-write-wins）。')
async def set_my_preference(
    body: SetPreferenceReq,
    current_user: CurrentUser = Depends(get_current_user),
    app_service: UserPreferenceApplicationService = Depends(get_preference_app_service),
) -> PreferenceResp:
    saved = await app_service.set_value(body, current_user)
    return PreferenceResp(**saved.model_dump())


@self_preference_router.delete('', status_code=status.HTTP_204_NO_CONTENT,
                               summary='清除我的偏好（reset 回默认）',
                               description='按 `client` / `namespace` / `key` 过滤物理删除；'
                                           '全部省略 = 清空我的全部偏好；按 key 删除必须带 namespace。幂等。')
async def delete_my_preferences(
    filters: Annotated[DeletePreferencesReq, Query()],
    current_user: CurrentUser = Depends(get_current_user),
    app_service: UserPreferenceApplicationService = Depends(get_preference_app_service),
) -> None:
    await app_service.reset(current_user, filters)
