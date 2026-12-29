import pytest

from app.iam.application.common.exceptions import SessionRequiredException
from app.iam.application.current_user.services import CurrentUserApplicationService
from app.iam.domain.current_user.entities import AuthContext, CurrentUser
from app.iam.domain.shared.enums import AuthMethodEnum
from app.iam.domain.shared.value_objects import DataScopeSpec, UserId
from app.iam.domain.user.enums import UserTypeEnum


def make_service() -> CurrentUserApplicationService:
    return CurrentUserApplicationService(
        user_repo=object(),
        current_user_repo=object(),
        current_user_snapshot=object(),
        session_manager=object(),
        audit_log_writer=object(),
        in_transaction=object(),
        session_ttl_seconds=60,
    )


def make_api_key_user() -> CurrentUser:
    return CurrentUser(
        user_id=UserId.new(),
        username='operator',
        nickname='operator',
        user_type=UserTypeEnum.ADMIN_CREATED,
        data_scope_spec=DataScopeSpec.all(),
        dept=None,
        permission_codes=[
            'iam:current_user:admin_read_sessions',
            'iam:current_user:admin_revoke_sessions',
            'iam:current_user:admin_revoke_users',
        ],
        auth=AuthContext(method=AuthMethodEnum.API_KEY),
    )


async def test_admin_session_operations_require_session() -> None:
    """会话管理是敏感账户操作：API Key 即使持有对应权限也必须被拒。"""
    service = make_service()
    current_user = make_api_key_user()

    with pytest.raises(SessionRequiredException):
        await service.list_sessions(current_user)
    with pytest.raises(SessionRequiredException):
        await service.revoke_sessions(UserId.new(), ['session-1'], current_user)
    with pytest.raises(SessionRequiredException):
        await service.revoke_users([UserId.new()], current_user)
