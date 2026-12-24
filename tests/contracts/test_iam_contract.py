import ast
from pathlib import Path
from uuid import uuid4

from app.contracts.iam import (
    ApiKeyId,
    AuthContext,
    AuthMethodEnum,
    CurrentUser,
    DataScopeEnum,
    DataScopeSpec,
    DeptId,
    DeptSummary,
    RoleId,
    RoleSummary,
    UserId,
    UserTypeEnum,
)
from app.iam.domain.shared.enums import (
    AuthMethodEnum as ProviderAuthMethodEnum,
    DataScopeEnum as ProviderDataScopeEnum,
)
from app.iam.domain.user.enums import UserTypeEnum as ProviderUserTypeEnum
from app.iam.interface.python.auth.schemas import CurrentUserResp


def _values(enum_cls) -> set[str]:
    return {member.value for member in enum_cls}


def test_enum_values_match_provider() -> None:
    assert _values(UserTypeEnum) == _values(ProviderUserTypeEnum)
    assert _values(AuthMethodEnum) == _values(ProviderAuthMethodEnum)
    assert _values(DataScopeEnum) == _values(ProviderDataScopeEnum)


def test_current_user_resp_maps_to_contract_current_user() -> None:
    user_id, role_id, dept_id = uuid4(), uuid4(), uuid4()
    parent_id, api_key_id = uuid4(), uuid4()
    resp = CurrentUserResp.model_validate({
        'user_id': str(user_id),
        'username': 'alice',
        'nickname': 'Alice',
        'user_type': 'admin_created',
        'data_scope_spec': {
            'kind': 'custom',
            'dept_ids': [str(dept_id)],
            'actor_id': str(user_id),
        },
        'roles': [{'id': str(role_id), 'code': 'admin', 'name': '管理员'}],
        'dept': {
            'id': str(dept_id),
            'name': '研发部',
            'ancestors': [str(parent_id), str(dept_id)],
        },
        'permission_codes': ['monitor:audit_log:read'],
        'auth': {
            'method': 'api_key',
            'api_key_id': str(api_key_id),
            'api_key_name': 'ci',
        },
    })

    user = CurrentUser.model_validate(resp.model_dump())

    assert isinstance(user.user_id, UserId)
    assert user.user_id.value == user_id
    assert user.user_type is UserTypeEnum.ADMIN_CREATED
    assert user.data_scope_spec == DataScopeSpec(
        kind=DataScopeEnum.CUSTOM,
        dept_ids=frozenset({DeptId(dept_id)}),
        actor_id=UserId(user_id),
    )
    assert isinstance(user.dept, DeptSummary)
    assert user.dept.id == DeptId(dept_id)
    assert user.dept.ancestors == (DeptId(parent_id), DeptId(dept_id))
    assert user.roles == [
        RoleSummary(id=RoleId(role_id), code='admin', name='管理员')]
    assert user.permission_codes == ['monitor:audit_log:read']
    assert user.has_permission('monitor:audit_log:read')
    assert not user.has_permission('monitor:system:read')
    assert isinstance(user.auth, AuthContext)
    assert user.auth.method is AuthMethodEnum.API_KEY
    assert isinstance(user.auth.api_key_id, ApiKeyId)
    assert user.auth.api_key_id.value == api_key_id


def test_contract_has_no_provider_or_infra_imports() -> None:
    root = Path(__file__).resolve().parents[2] / 'app' / 'contracts' / 'iam'
    forbidden = ('app.iam', 'fastapi', 'tortoise', 'redis', 'app.core.infrastructure')
    for path in root.rglob('*.py'):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                imported = [node.module or '']
            else:
                continue
            for name in imported:
                for prefix in forbidden:
                    assert not (name == prefix or name.startswith(f'{prefix}.')), (
                        f'{path} imports forbidden module {name}')
