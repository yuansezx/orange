from uuid import uuid4

import pytest

from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.exceptions import (
    GroupOwnerCycleException,
    InvalidGroupNameException,
    InvalidGroupStateException,
)
from app.collaboration.domain.shared.enums import GroupOwnerKindEnum, GroupStatusEnum
from app.collaboration.domain.shared.value_objects import GroupId
from tests.factories import NOW, make_group


def test_name_is_validated() -> None:
    with pytest.raises(InvalidGroupNameException):
        make_group(name='')
    with pytest.raises(InvalidGroupNameException):
        make_group(name='x' * 65)


def test_group_cannot_own_itself() -> None:
    group_id = GroupId.new()
    with pytest.raises(GroupOwnerCycleException):
        Group(
            id=group_id,
            name='group',
            owner_kind=GroupOwnerKindEnum.GROUP,
            owner_id=group_id.value,
            status=GroupStatusEnum.ACTIVE,
            created_at=NOW,
            created_by=uuid4(),
        )


def test_transfer_owner_rejects_dissolved_group() -> None:
    group = make_group()
    operator = uuid4()
    group.dissolve(operator)
    with pytest.raises(InvalidGroupStateException):
        group.transfer_owner(GroupOwnerKindEnum.USER, uuid4(), operator)


def test_reassign_owner_allows_dissolved_group() -> None:
    group = make_group()
    operator = uuid4()
    replacement = uuid4()
    group.dissolve(operator)
    group.reassign_owner(GroupOwnerKindEnum.USER, replacement, operator)
    assert group.owner_id == replacement


def test_archive_and_unarchive() -> None:
    group = make_group()
    operator = uuid4()
    group.archive(operator)
    assert group.is_archived is True
    with pytest.raises(InvalidGroupStateException):
        group.archive(operator)
    group.unarchive(operator)
    assert group.is_archived is False
    with pytest.raises(InvalidGroupStateException):
        group.unarchive(operator)


def test_dissolve_and_restore() -> None:
    group = make_group()
    operator = uuid4()
    group.dissolve(operator)
    assert group.is_deleted is True
    assert group.deleted_by == operator
    group.restore(operator)
    assert group.is_deleted is False


def test_content_gates() -> None:
    operator = uuid4()
    archived = make_group(status=GroupStatusEnum.ARCHIVED)
    with pytest.raises(InvalidGroupStateException):
        archived.ensure_content_mutable()
    with pytest.raises(InvalidGroupStateException):
        archived.ensure_accepts_inbound_share()
    with pytest.raises(InvalidGroupStateException):
        archived.ensure_transferable()

    dissolved = make_group()
    dissolved.dissolve(operator)
    with pytest.raises(InvalidGroupStateException):
        dissolved.ensure_content_mutable()
    with pytest.raises(InvalidGroupStateException):
        dissolved.ensure_accepts_inbound_share()
    with pytest.raises(InvalidGroupStateException):
        dissolved.ensure_transferable()
