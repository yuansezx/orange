from uuid import uuid4

import pytest

from app.collaboration.domain.group_join_request.entities import (
    JOIN_REQUEST_MESSAGE_MAX_LENGTH,
    GroupJoinRequest,
)
from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.collaboration.domain.group_join_request.exceptions import (
    InvalidGroupJoinRequestException,
    InvalidGroupJoinRequestStateException,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import UserId


def _make_request(*, message: str | None = '想加入') -> GroupJoinRequest:
    user_id = UserId(uuid4())
    return GroupJoinRequest.create(
        group_id=GroupId.new(),
        user_id=user_id,
        message=message,
        created_by=user_id,
    )


def test_create_sets_pending_and_active_key() -> None:
    request = _make_request(message='  你好  ')
    assert request.status is GroupJoinRequestStatusEnum.PENDING
    assert request.message == '你好'
    assert request.active_key == f'{request.group_id.value}:{request.user_id.value}'
    assert request.is_pending is True


def test_blank_message_becomes_none() -> None:
    assert _make_request(message='   ').message is None


def test_message_too_long_is_rejected() -> None:
    with pytest.raises(InvalidGroupJoinRequestException):
        _make_request(message='x' * (JOIN_REQUEST_MESSAGE_MAX_LENGTH + 1))


def test_accept_clears_active_key_and_records_resolver() -> None:
    request = _make_request()
    operator = UserId(uuid4())
    request.accept(operator)
    assert request.status is GroupJoinRequestStatusEnum.ACCEPTED
    assert request.active_key is None
    assert request.resolved_by == operator
    assert request.resolved_at is not None
    assert request.is_terminal is True
    with pytest.raises(InvalidGroupJoinRequestStateException):
        request.cancel(operator)


def test_reject_and_cancel() -> None:
    rejected = _make_request()
    rejected.reject(UserId(uuid4()))
    assert rejected.status is GroupJoinRequestStatusEnum.REJECTED
    assert rejected.active_key is None

    cancelled = _make_request()
    applicant = cancelled.user_id
    cancelled.cancel(applicant)
    assert cancelled.status is GroupJoinRequestStatusEnum.CANCELLED
    assert cancelled.resolved_by == applicant
    with pytest.raises(InvalidGroupJoinRequestStateException):
        cancelled.reject(UserId(uuid4()))


def test_invalidate_records_reason() -> None:
    request = _make_request()
    request.invalidate('组已归档', UserId(uuid4()))
    assert request.status is GroupJoinRequestStatusEnum.INVALIDATED
    assert request.invalid_reason == '组已归档'
    assert request.active_key is None
    with pytest.raises(InvalidGroupJoinRequestStateException):
        request.invalidate('再次失效', None)
