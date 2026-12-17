from uuid import uuid4

from app.collaboration.application.common.dto import OperatorIn
from app.collaboration.application.common.services import (
    GroupAccessService,
    GroupRefService,
    OperatorContextService,
    UserRefService,
)
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group_resource.enums import ResourcePermissionEnum
from app.collaboration.domain.shared.enums import GroupRoleEnum
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import (
    ApiKeyId,
    AuthMethodEnum,
    CurrentUser,
    UserId,
    UserTypeEnum,
)
from tests.factories import NOW, make_group


class _EmptyDirectory:
    async def get_users(self, user_ids):
        return []


class _NoopGroupRepo:
    async def get(self, group_id):
        return None


class _FakeAuthz:
    def __init__(self, *, can_result: bool = False,
                 role: GroupRoleEnum | None = None,
                 roles_by_role: dict[GroupRoleEnum, set] | None = None,
                 direct_ids: set | None = None,
                 allowed_resources: set | None = None,
                 participants: set | None = None) -> None:
        self.can_result = can_result
        self.role = role
        self.roles_by_role = roles_by_role or {}
        self.direct_ids = direct_ids or set()
        self.allowed_resources = allowed_resources or set()
        self.participants_result = participants or set()
        self.calls: list[tuple] = []

    async def can(self, user_id, group_id, capability) -> bool:
        self.calls.append(('can', user_id, group_id, capability))
        return self.can_result

    async def resolve_role(self, user_id, group_id) -> GroupRoleEnum | None:
        self.calls.append(('resolve_role', user_id, group_id))
        return self.role

    async def list_group_ids_by_role(self, user_id, role) -> set:
        self.calls.append(('list_group_ids_by_role', user_id, role))
        return self.roles_by_role.get(role, set())

    async def list_direct_group_ids(self, user_id) -> set:
        self.calls.append(('list_direct_group_ids', user_id))
        return self.direct_ids

    async def can_resource(self, user_id, *, module_code, resource_type,
                           resource_id, permission) -> bool:
        self.calls.append(
            ('can_resource', user_id, module_code, resource_type,
             resource_id, permission))
        return self.can_result

    async def list_allowed_resources(self, user_id, *, module_code,
                                     resource_type, permission) -> set:
        self.calls.append(
            ('list_allowed_resources', user_id, module_code, resource_type,
             permission))
        return self.allowed_resources

    async def participants(self, group_id) -> set:
        self.calls.append(('participants', group_id))
        return self.participants_result


class _FakeGroupRepo:
    def __init__(self, groups) -> None:
        self.groups = groups
        self.include_deleted: bool | None = None

    async def get_by_ids(self, group_ids, *, include_deleted=False):
        self.include_deleted = include_deleted
        by_id = {group.id: group for group in self.groups}
        return [by_id[group_id] for group_id in group_ids if group_id in by_id]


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


async def test_group_access_has_no_super_admin_bypass() -> None:
    admin = CurrentUser.model_validate({
        'user_id': str(uuid4()),
        'username': 'admin',
        'nickname': 'Admin',
        'user_type': 'super_admin',
        'data_scope_spec': {'kind': 'all'},
        'dept': None,
    })
    authz = _FakeAuthz(can_result=False, role=None)
    access = GroupAccessService(_NoopGroupRepo(), authz)
    group_id = uuid4()

    assert not await access.can(
        admin, GroupId(group_id), GroupCapabilityEnum.GROUP_UPDATE)
    assert await access.resolve_role(admin, GroupId(group_id)) is None
    assert not await access.can_capability(
        admin.user_id.value, group_id, GroupCapabilityEnum.GROUP_UPDATE)
    assert await access.resolve_role_for_user(admin.user_id.value, group_id) is None


async def test_group_access_scope_assembles_roles() -> None:
    group1, group2 = GroupId.new(), GroupId.new()
    authz = _FakeAuthz(
        roles_by_role={
            GroupRoleEnum.OWNER: {group1.value},
            GroupRoleEnum.MANAGER: {group2.value},
            GroupRoleEnum.MEMBER: {group1.value},
        },
        direct_ids={group1.value},
    )
    access = GroupAccessService(_NoopGroupRepo(), authz)
    user_id = uuid4()

    scope = await access.resolve_scope(user_id)

    assert scope.user_id == user_id
    assert scope.direct_group_ids == frozenset({group1.value})
    assert scope.effective_group_ids == frozenset({group1.value, group2.value})
    assert scope.governance_group_ids == frozenset({group1.value, group2.value})
    assert scope.participant_group_ids == frozenset({group1.value, group2.value})
    assert [(item.group_id, item.role) for item in scope.roles] == [
        (group1, GroupRoleEnum.OWNER),
        (group2, GroupRoleEnum.MANAGER),
    ]


async def test_group_access_delegates_resource_and_participant_queries() -> None:
    user_id, group_id, resource_id = uuid4(), uuid4(), uuid4()
    authz = _FakeAuthz(
        can_result=True,
        allowed_resources={resource_id},
        participants={user_id},
    )
    access = GroupAccessService(_NoopGroupRepo(), authz)

    assert await access.can_resource(
        user_id, module_code='tools', resource_type='task',
        resource_id=resource_id, permission=ResourcePermissionEnum.VIEW)
    assert await access.list_allowed_resources(
        user_id, module_code='tools', resource_type='task',
        permission=ResourcePermissionEnum.EDIT) == {resource_id}
    assert await access.participants(group_id) == {user_id}
    assert ('can_resource', user_id, 'tools', 'task', resource_id,
            ResourcePermissionEnum.VIEW) in authz.calls
    assert ('list_allowed_resources', user_id, 'tools', 'task',
            ResourcePermissionEnum.EDIT) in authz.calls
    assert ('participants', group_id) in authz.calls


async def test_group_ref_service_get_refs_includes_deleted() -> None:
    active = make_group(name='active')
    deleted = make_group(name='deleted', deleted_at=NOW)
    repo = _FakeGroupRepo([active, deleted])
    service = GroupRefService(repo)

    refs = await service.get_refs([active.id, deleted.id])
    by_id = {ref.id: ref for ref in refs}

    assert repo.include_deleted is True
    assert by_id[active.id].name == 'active'
    assert by_id[active.id].deleted is False
    assert by_id[deleted.id].deleted is True
    assert await service.get_refs([]) == []
