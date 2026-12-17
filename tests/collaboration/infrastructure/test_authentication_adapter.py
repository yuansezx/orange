from uuid import uuid4

import pytest

from app.collaboration.application.common.decorators import (
    requires_permission,
    requires_session,
)
from app.collaboration.application.common.exceptions import (
    CollaborationPermissionDeniedException,
    CollaborationSessionRequiredException,
    CollaborationUnauthenticatedException,
)
from app.collaboration.infrastructure.adapters import authentication_adapter as adapter_module
from app.collaboration.infrastructure.adapters.authentication_adapter import AuthenticationAdapter
from app.contracts.iam import AuthContext, AuthMethodEnum, CurrentUser, UserId
from app.iam.application.common.exceptions import InvalidTokenException
from app.iam.interface.python.auth.schemas import CurrentUserResp


def _iam_resp(**overrides) -> CurrentUserResp:
    data = {
        'user_id': str(uuid4()),
        'username': 'alice',
        'nickname': 'Alice',
        'user_type': 'admin_created',
        'data_scope_spec': {'kind': 'all'},
        'roles': [],
        'dept': None,
        'permission_codes': ['collaboration:group:read'],
        'auth': {'method': 'session'},
    }
    data.update(overrides)
    return CurrentUserResp.model_validate(data)


def _contract_user(**overrides) -> CurrentUser:
    data = {
        'user_id': str(uuid4()),
        'username': 'u',
        'nickname': 'n',
        'user_type': 'admin_created',
        'data_scope_spec': {'kind': 'all'},
        'dept': None,
        'permission_codes': ['collaboration:group:read'],
        'auth': {'method': 'session'},
    }
    data.update(overrides)
    return CurrentUser.model_validate(data)


async def test_adapter_maps_iam_response_to_contract_current_user(monkeypatch) -> None:
    resp = _iam_resp()

    async def fake_get_current_user(token: str) -> CurrentUserResp:
        assert token == 'tok'
        return resp

    monkeypatch.setattr(adapter_module, 'iam_get_current_user', fake_get_current_user)

    user = await AuthenticationAdapter().authenticate('tok')

    assert isinstance(user, CurrentUser)
    assert isinstance(user.user_id, UserId)
    assert user.user_id.value == resp.user_id.value
    assert isinstance(user.auth, AuthContext)
    assert user.auth.method is AuthMethodEnum.SESSION
    assert user.has_permission('collaboration:group:read')
    assert not user.has_permission('collaboration:group:create')


async def test_adapter_translates_invalid_token(monkeypatch) -> None:
    async def fake_get_current_user(token: str) -> CurrentUserResp:
        raise InvalidTokenException('无效令牌')

    monkeypatch.setattr(adapter_module, 'iam_get_current_user', fake_get_current_user)

    with pytest.raises(CollaborationUnauthenticatedException):
        await AuthenticationAdapter().authenticate('bad')


async def test_collaboration_decorators_use_contract_semantics() -> None:
    class Service:
        @requires_permission('collaboration:group:read')
        async def guarded(self, current_user: CurrentUser) -> str:
            return 'ok'

        @requires_session
        async def session_only(self, current_user: CurrentUser) -> str:
            return 'ok'

    assert await Service().guarded(current_user=_contract_user()) == 'ok'

    with pytest.raises(CollaborationPermissionDeniedException):
        await Service().guarded(current_user=_contract_user(permission_codes=[]))

    admin = _contract_user(user_type='super_admin', permission_codes=[])
    assert await Service().guarded(current_user=admin) == 'ok'

    assert await Service().session_only(current_user=_contract_user()) == 'ok'
    with pytest.raises(CollaborationSessionRequiredException):
        await Service().session_only(
            current_user=_contract_user(auth={'method': 'api_key'}))
