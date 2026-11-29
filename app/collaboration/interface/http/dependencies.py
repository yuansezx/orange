"""collaboration HTTP 边界的身份提取与请求级 GroupScope。

身份 → CurrentUser；组范围 → GroupScope（直接成员 / owner / 参与关系，实时解析）。
权限判定不在接口层，由应用服务的功能码装饰器 + 组内 capability 负责。
"""
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.common.exceptions import (
    CollaborationUnauthenticatedException,
)
from app.collaboration.application.common.ports import AuthenticationPort
from app.collaboration.domain.group.services import GroupScopeResolver
from app.collaboration.domain.shared.value_objects import GroupScope
from app.collaboration.interface.dependences import (
    get_authentication,
    get_group_scope_resolver,
)

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    if credentials is None:
        raise CollaborationUnauthenticatedException('未提供有效凭证')
    return credentials.credentials


async def get_current_user(
    token: str = Depends(get_bearer_token),
    authentication: AuthenticationPort = Depends(get_authentication),
) -> CurrentUser:
    return await authentication.authenticate(token)


async def get_group_scope(
    current_user: CurrentUser = Depends(get_current_user),
    resolver: GroupScopeResolver = Depends(get_group_scope_resolver),
) -> GroupScope:
    return await resolver.resolve_scope(current_user.user_id)
