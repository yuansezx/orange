import pytest

from app.iam.domain.dept.exceptions import DeptCycleException, InvalidDeptNameException
from app.iam.domain.shared.enums import StatusEnum
from app.iam.domain.shared.value_objects import UserId
from tests.factories import make_dept


def test_name_is_validated() -> None:
    with pytest.raises(InvalidDeptNameException):
        make_dept(name='')
    with pytest.raises(InvalidDeptNameException):
        make_dept(name='x' * 65)


def test_move_to_root_clears_ancestors() -> None:
    operator = UserId.new()
    parent = make_dept(name='parent')
    dept = make_dept(name='child', parent_id=parent.id, ancestors=[parent.id])
    dept.move_under(None, operator)
    assert dept.parent_id is None
    assert dept.ancestors == []


def test_move_under_parent_rebuilds_ancestors() -> None:
    operator = UserId.new()
    root = make_dept(name='root')
    parent = make_dept(name='parent', parent_id=root.id, ancestors=[root.id])
    dept = make_dept(name='child')
    dept.move_under(parent, operator)
    assert dept.parent_id == parent.id
    assert dept.ancestors == [root.id, parent.id]


def test_move_under_self_is_rejected() -> None:
    dept = make_dept(name='dept')
    with pytest.raises(DeptCycleException):
        dept.move_under(dept, UserId.new())


def test_move_under_descendant_is_rejected() -> None:
    root = make_dept(name='root')
    child = make_dept(name='child', parent_id=root.id, ancestors=[root.id])
    with pytest.raises(DeptCycleException):
        root.move_under(child, UserId.new())


def test_delete_and_restore_keep_status() -> None:
    operator = UserId.new()
    dept = make_dept(status=StatusEnum.DISABLED)
    dept.delete(operator)
    assert dept.is_deleted is True
    assert dept.status is StatusEnum.DISABLED
    dept.restore(operator)
    assert dept.is_deleted is False
    assert dept.status is StatusEnum.DISABLED
