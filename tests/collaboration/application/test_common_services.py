from uuid import uuid4

from app.collaboration.application.common.dto import OperatorIn
from app.collaboration.application.common.services import (
    OperatorContextService,
    UserRefService,
)
from app.contracts.iam import ApiKeyId, AuthMethodEnum, CurrentUser, UserId, UserTypeEnum


class _EmptyDirectory:
    async def get_users(self, user_ids):
        return []


async def test_operator_context_builds_contract_current_user() -> None:
    service = OperatorContextService(UserRefService(_EmptyDirectory()))
    user_id = uuid4()
    api_key_id = uuid4()

    operator = await service.build(OperatorIn(
        user_id=user_id,
        auth_method=AuthMethodEnum.API_KEY,
        api_key_id=api_key_id,
    ))

    assert isinstance(operator, CurrentUser)
    assert isinstance(operator.user_id, UserId)
    assert operator.user_id.value == user_id
    assert operator.user_type is UserTypeEnum.ADMIN_CREATED
    assert operator.auth is not None
    assert operator.auth.method is AuthMethodEnum.API_KEY
    assert isinstance(operator.auth.api_key_id, ApiKeyId)
    assert operator.auth.api_key_id.value == api_key_id

    admin = await service.build(OperatorIn(user_id=user_id, is_super_admin=True))
    assert admin.user_type is UserTypeEnum.SUPER_ADMIN
