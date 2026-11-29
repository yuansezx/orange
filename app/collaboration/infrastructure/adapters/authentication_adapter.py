"""认证防腐适配器：iam 的 token → 用户视图 → collaboration 本地 CurrentUser。"""
from app.core.exceptions import BusinessBaseException
from app.collaboration.application.common.dto import AuthContext, CurrentUser
from app.collaboration.application.common.enums import AuthMethodEnum, UserTypeEnum
from app.collaboration.application.common.exceptions import (
    CollaborationUnauthenticatedException,
)
from app.collaboration.application.common.ports import AuthenticationPort
from app.iam.interface.python import get_current_user as iam_get_current_user


class AuthenticationAdapter(AuthenticationPort):

    async def authenticate(self, token: str) -> CurrentUser:
        try:
            resp = await iam_get_current_user(token)
        except BusinessBaseException as exc:
            if exc.code == 'IAM_INVALID_TOKEN':
                raise CollaborationUnauthenticatedException('无效令牌') from exc
            raise

        auth = None
        if resp.auth is not None:
            auth = AuthContext(
                method=AuthMethodEnum(resp.auth.method.value),
                api_key_id=(resp.auth.api_key_id.value
                            if resp.auth.api_key_id else None),
            )
        return CurrentUser(
            user_id=resp.user_id.value,
            username=resp.username,
            nickname=resp.nickname,
            user_type=UserTypeEnum(resp.user_type.value),
            permission_codes=frozenset(resp.permission_codes or ()),
            auth=auth,
        )
