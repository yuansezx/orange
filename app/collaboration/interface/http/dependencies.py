"""collaboration HTTP 边界的身份提取。

身份 → CurrentUser；组内能力由应用层经 ReBAC 引擎判定，不在接口层解析。
"""
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.common.exceptions import (
    CollaborationUnauthenticatedException,
)
from app.collaboration.application.common.ports import AuthenticationPort
from app.collaboration.interface.dependences import get_authentication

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
