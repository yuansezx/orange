"""认证能力的防腐适配器：iam 的 token → 用户视图 → 契约 CurrentUser。"""
from app.contracts.iam import CurrentUser
from app.core.exceptions import BusinessBaseException
from app.iam.interface.python import get_current_user as iam_get_current_user
from app.monitor.application.common.exceptions import MonitorUnauthenticatedException
from app.monitor.application.common.ports import AuthenticationPort


class AuthenticationAdapter(AuthenticationPort):

    async def authenticate(self, token: str) -> CurrentUser:
        try:
            resp = await iam_get_current_user(token)
        except BusinessBaseException as exc:
            if exc.code == 'IAM_INVALID_TOKEN':
                raise MonitorUnauthenticatedException('无效令牌') from exc
            raise
        # iam 响应 schema → 契约消费侧模型（字段同名，裸 UUID 自动转契约 VO）
        return CurrentUser.model_validate(resp.model_dump())
