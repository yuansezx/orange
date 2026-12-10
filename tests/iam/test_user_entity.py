import pytest

from app.iam.domain.shared.enums import StatusEnum
from app.iam.domain.shared.value_objects import UserId
from app.iam.domain.user.entities import User
from app.iam.domain.user.enums import UserTypeEnum
from app.iam.domain.user.exceptions import (
    InvalidNicknameException,
    InvalidUsernameException,
    PasswordPolicyViolationException,
    ReservedUsernameException,
    SuperAdminSelfDisableException,
    UserImmutableException,
)
from tests.factories import NOW, make_user


def _create_user(password: str, **overrides) -> User:
    fields = {
        'id': UserId.new(),
        'username': 'bob',
        'user_type': UserTypeEnum.ADMIN_CREATED,
        'status': StatusEnum.ACTIVE,
        'created_at': NOW,
        'created_by': UserId.new(),
    }
    fields.update(overrides)
    return User.create_with_password(password, **fields)


def test_nickname_defaults_to_username() -> None:
    assert make_user(username='alice').nickname == 'alice'


def test_blank_nickname_falls_back_to_username() -> None:
    assert make_user(username='alice', nickname='   ').nickname == 'alice'


def test_username_length_is_validated() -> None:
    with pytest.raises(InvalidUsernameException):
        make_user(username='x' * 33)


def test_nickname_length_is_validated() -> None:
    with pytest.raises(InvalidNicknameException):
        make_user(nickname='x' * 33)


def test_reserved_username_requires_super_admin() -> None:
    with pytest.raises(ReservedUsernameException):
        make_user(username='admin')
    assert make_user(username='admin', user_type=UserTypeEnum.SUPER_ADMIN).username == 'admin'


def test_create_with_password_sets_policy_flags() -> None:
    user = _create_user('password123')
    assert user.need_change_password is True
    assert user.verify_password('password123') is True


def test_password_too_short_or_too_long() -> None:
    with pytest.raises(PasswordPolicyViolationException):
        _create_user('short')
    with pytest.raises(PasswordPolicyViolationException):
        _create_user('x' * 73)


def test_change_password_rejects_same_password() -> None:
    user = _create_user('password123')
    with pytest.raises(PasswordPolicyViolationException):
        user.change_password('password123', UserId.new())


def test_change_password_updates_hash_and_flag() -> None:
    operator = UserId.new()
    user = _create_user('password123')
    user.change_password('new-password-123', operator)
    assert user.verify_password('new-password-123') is True
    assert user.need_change_password is False
    assert user.password_updated_at is not None
    assert user.updated_by == operator


def test_reset_password_requires_change_on_next_login() -> None:
    user = _create_user('password123')
    user.reset_password('new-password-123', UserId.new())
    assert user.need_change_password is True


def test_system_user_is_immutable() -> None:
    user = make_user(user_type=UserTypeEnum.SYSTEM)
    with pytest.raises(UserImmutableException):
        user.change_password('new-password-123', UserId.new())
    with pytest.raises(UserImmutableException):
        user.delete(UserId.new())


def test_super_admin_cannot_be_deleted() -> None:
    admin = make_user(username='admin', user_type=UserTypeEnum.SUPER_ADMIN)
    with pytest.raises(UserImmutableException):
        admin.delete(UserId.new())


def test_super_admin_cannot_disable_self() -> None:
    admin = make_user(username='admin', user_type=UserTypeEnum.SUPER_ADMIN)
    with pytest.raises(SuperAdminSelfDisableException):
        admin.change_status(StatusEnum.DISABLED, admin.id)
    admin.change_status(StatusEnum.DISABLED, UserId.new())
    assert admin.status is StatusEnum.DISABLED


def test_delete_does_not_touch_status() -> None:
    user = make_user(status=StatusEnum.DISABLED)
    operator = UserId.new()
    user.delete(operator)
    assert user.is_deleted is True
    assert user.deleted_by == operator
    assert user.status is StatusEnum.DISABLED
