"""认证防腐适配器：iam 的 token → 用户视图 → 契约 CurrentUser。"""
from app.collaboration.application.common.exceptions import (
    CollaborationUnauthenticatedException,
)
from app.collaboration.application.common.ports import AuthenticationPort
from app.contracts.iam import CurrentUser
from app.core.exceptions import BusinessBaseException
from app.iam.interface.python import get_current_user as iam_get_current_user


class AuthenticationAdapter(AuthenticationPort):

    async def authenticate(self, token: str) -> CurrentUser:
        try:
            resp = await iam_get_current_user(token)
        except BusinessBaseException as exc:
            if exc.code == 'IAM_INVALID_TOKEN':
                raise CollaborationUnauthenticatedException('无效令牌') from exc
            raise
        # iam 响应 schema → 契约消费侧模型（字段同名，裸 UUID 自动转契约 VO）
        return CurrentUser.model_validate(resp.model_dump())
