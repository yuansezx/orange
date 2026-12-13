import pytest

from app.iam.application.dept.dto import CreateDeptIn, UpdateDeptIn
from app.iam.application.dept.exceptions import (
    DeptHasUsersException,
    DeptNameConflictException,
    DeptParentUnavailableException,
)
from app.iam.application.dept.services import DeptApplicationService
from app.iam.domain.current_user.entities import CurrentUser
from app.iam.domain.dept.events import DeptStructureChanged
from app.iam.domain.shared.enums import StatusEnum
from app.iam.domain.shared.value_objects import DataScopeSpec, UserId
from app.iam.domain.user.enums import UserTypeEnum
from tests.factories import make_dept
from tests.fakes import (
    FakeAuditLogWriter,
    FakeDeptAccessService,
    FakeDeptRepository,
    FakeEventBus,
    FakeRoleRepository,
    FakeUserRepository,
    fake_transaction,
)


def make_super_admin() -> CurrentUser:
    return CurrentUser(
        user_id=UserId.new(),
        username='admin',
        nickname='admin',
        user_type=UserTypeEnum.SUPER_ADMIN,
        data_scope_spec=DataScopeSpec.all(),
        dept=None,
    )


def make_service(*, dept_repo: FakeDeptRepository,
                 user_repo: FakeUserRepository,
                 role_repo: FakeRoleRepository | None = None) -> DeptApplicationService:
    return DeptApplicationService(
        in_transaction=fake_transaction,
        dept_repo=dept_repo,
        user_repo=user_repo,
        dept_access_service=FakeDeptAccessService(),
        audit_service=object(),
        audit_log_writer=FakeAuditLogWriter(),
        dept_ref_service=object(),
        role_repo=role_repo or FakeRoleRepository(),
        event_bus=FakeEventBus(),
    )


async def test_delete_dept_cascades_subtree() -> None:
    root = make_dept(name='root')
    child = make_dept(name='child', parent_id=root.id, ancestors=[root.id])
    grandchild = make_dept(
        name='grandchild', parent_id=child.id, ancestors=[root.id, child.id])
    service = make_service(
        dept_repo=FakeDeptRepository([root, child, grandchild]),
        user_repo=FakeUserRepository(),
    )

    await service.delete_dept(child.id, make_super_admin())

    assert service.dept_repo.depts[child.id].is_deleted is True
    assert service.dept_repo.depts[grandchild.id].is_deleted is True
    assert service.dept_repo.depts[root.id].is_deleted is False

    audit = service.audit_log_writer.writes[-1]
    assert audit['action'] == 'delete'
    assert audit['detail']['subtree_count'] == 2

    event = service.event_bus.events[-1]
    assert isinstance(event, DeptStructureChanged)
    assert event.affected_dept_ids == frozenset({root.id})


async def test_delete_dept_rejects_when_subtree_has_users() -> None:
    root = make_dept(name='root')
    child = make_dept(name='child', parent_id=root.id, ancestors=[root.id])
    service = make_service(
        dept_repo=FakeDeptRepository([root, child]),
        user_repo=FakeUserRepository({child.id}),
    )

    with pytest.raises(DeptHasUsersException):
        await service.delete_dept(child.id, make_super_admin())

    assert service.dept_repo.depts[child.id].is_deleted is False
    assert service.audit_log_writer.writes == []


async def test_disable_dept_cascades_to_live_subtree_only() -> None:
    root = make_dept(name='root')
    child = make_dept(name='child', parent_id=root.id, ancestors=[root.id])
    removed = make_dept(name='removed', parent_id=root.id, ancestors=[root.id])
    removed.delete(UserId.new())
    service = make_service(
        dept_repo=FakeDeptRepository([root, child, removed]),
        user_repo=FakeUserRepository(),
    )

    await service.set_dept_status(root.id, StatusEnum.DISABLED, make_super_admin())

    assert service.dept_repo.depts[root.id].status is StatusEnum.DISABLED
    assert service.dept_repo.depts[child.id].status is StatusEnum.DISABLED
    assert service.dept_repo.depts[removed.id].status is StatusEnum.ACTIVE

    audit = service.audit_log_writer.writes[-1]
    assert audit['action'] == 'change_status'
    assert audit['detail'] == {'from': 'active', 'to': 'disabled'}


async def test_create_dept_builds_ancestors_and_publishes_event() -> None:
    parent = make_dept(name='parent')
    service = make_service(
        dept_repo=FakeDeptRepository([parent]),
        user_repo=FakeUserRepository(),
    )

    dept = await service.create_dept(
        CreateDeptIn(name='child', parent_id=parent.id), make_super_admin())

    assert dept.parent_id == parent.id
    assert dept.ancestors == [parent.id]
    assert service.dept_repo.depts[dept.id] is dept

    audit = service.audit_log_writer.writes[-1]
    assert audit['action'] == 'create'
    assert audit['detail']['parent_id'] == str(parent.id.value)

    event = service.event_bus.events[-1]
    assert isinstance(event, DeptStructureChanged)
    assert event.affected_dept_ids == frozenset({parent.id})


async def test_create_dept_rejects_duplicate_sibling_name() -> None:
    existing = make_dept(name='child')
    service = make_service(
        dept_repo=FakeDeptRepository([existing]),
        user_repo=FakeUserRepository(),
    )

    with pytest.raises(DeptNameConflictException):
        await service.create_dept(CreateDeptIn(name='child'), make_super_admin())

    assert len(service.dept_repo.depts) == 1
    assert service.audit_log_writer.writes == []


async def test_move_dept_rewrites_descendants_and_publishes_affected() -> None:
    root = make_dept(name='root')
    mid = make_dept(name='mid', parent_id=root.id, ancestors=[root.id])
    child = make_dept(name='child', parent_id=mid.id, ancestors=[root.id, mid.id])
    grandchild = make_dept(
        name='grandchild', parent_id=child.id,
        ancestors=[root.id, mid.id, child.id])
    service = make_service(
        dept_repo=FakeDeptRepository([root, mid, child, grandchild]),
        user_repo=FakeUserRepository(),
    )

    await service.update_dept(
        UpdateDeptIn(id=child.id, parent_id=root.id), make_super_admin())

    assert service.dept_repo.depts[child.id].parent_id == root.id
    assert service.dept_repo.depts[child.id].ancestors == [root.id]
    assert service.dept_repo.depts[grandchild.id].ancestors == [root.id, child.id]

    event = service.event_bus.events[-1]
    assert event.affected_dept_ids == frozenset({mid.id, child.id, grandchild.id})


async def test_restore_dept_downgrades_when_ancestor_inactive() -> None:
    parent = make_dept(name='parent', status=StatusEnum.DISABLED)
    dept = make_dept(name='child', parent_id=parent.id, ancestors=[parent.id])
    dept.delete(UserId.new())
    service = make_service(
        dept_repo=FakeDeptRepository([parent, dept]),
        user_repo=FakeUserRepository(),
    )

    await service.restore_dept(dept.id, make_super_admin())

    restored = service.dept_repo.depts[dept.id]
    assert restored.is_deleted is False
    assert restored.status is StatusEnum.DISABLED


async def test_restore_dept_rejects_when_parent_deleted() -> None:
    parent = make_dept(name='parent')
    parent.delete(UserId.new())
    dept = make_dept(name='child', parent_id=parent.id, ancestors=[parent.id])
    dept.delete(UserId.new())
    service = make_service(
        dept_repo=FakeDeptRepository([parent, dept]),
        user_repo=FakeUserRepository(),
    )

    with pytest.raises(DeptParentUnavailableException):
        await service.restore_dept(dept.id, make_super_admin())

    assert service.dept_repo.depts[dept.id].is_deleted is True


async def test_hard_delete_dept_cleans_references() -> None:
    root = make_dept(name='root')
    child = make_dept(name='child', parent_id=root.id, ancestors=[root.id])
    root.delete(UserId.new())
    child.delete(UserId.new())
    dept_repo = FakeDeptRepository([root, child])
    user_repo = FakeUserRepository({root.id})
    role_repo = FakeRoleRepository()
    service = make_service(
        dept_repo=dept_repo, user_repo=user_repo, role_repo=role_repo)

    await service.hard_delete_dept(root.id, make_super_admin())

    assert dept_repo.depts == {}
    assert role_repo.removed_custom_depts == [root.id, child.id]
    assert user_repo.dept_ids_with_users == set()

    event = service.event_bus.events[-1]
    assert event.affected_dept_ids == frozenset({root.id, child.id})
