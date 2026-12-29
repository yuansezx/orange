"""测试数据构造：只依赖领域实体，不触库。"""
from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.shared.enums import GroupOwnerKindEnum, GroupStatusEnum
from app.collaboration.domain.shared.value_objects import GroupId
from app.iam.domain.dept.entities import Dept
from app.iam.domain.preference.entities import UserPreference
from app.iam.domain.shared.enums import StatusEnum
from app.iam.domain.shared.value_objects import DeptId, PreferenceId, UserId
from app.iam.domain.user.entities import User
from app.iam.domain.user.enums import UserTypeEnum

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def make_user(*, username: str = 'user1',
              user_type: UserTypeEnum = UserTypeEnum.ADMIN_CREATED,
              status: StatusEnum = StatusEnum.ACTIVE,
              **overrides) -> User:
    fields = {
        'id': UserId.new(),
        'username': username,
        'password_hash': 'not-a-real-hash',
        'user_type': user_type,
        'status': status,
        'need_change_password': False,
        'created_at': NOW,
        'created_by': UserId.new(),
    }
    fields.update(overrides)
    return User(**fields)


def make_dept(*, name: str = 'dept', parent_id: DeptId | None = None,
              ancestors: list[DeptId] | None = None,
              status: StatusEnum = StatusEnum.ACTIVE,
              **overrides) -> Dept:
    fields = {
        'id': DeptId.new(),
        'name': name,
        'parent_id': parent_id,
        'ancestors': ancestors or [],
        'status': status,
        'created_at': NOW,
        'created_by': UserId.new(),
    }
    fields.update(overrides)
    return Dept(**fields)


def make_preference(*, client: str = 'web', namespace: str = 'ns',
                    key: str = 'k', value='v', user_id: UserId | None = None,
                    **overrides) -> UserPreference:
    fields = {
        'id': PreferenceId.new(),
        'user_id': user_id or UserId.new(),
        'client': client,
        'namespace': namespace,
        'key': key,
        'value': value,
        'created_at': NOW,
        'updated_at': NOW,
    }
    fields.update(overrides)
    return UserPreference(**fields)


def make_group(*, name: str = 'group',
               owner_kind: GroupOwnerKindEnum = GroupOwnerKindEnum.USER,
               owner_id: UUID | None = None,
               status: GroupStatusEnum = GroupStatusEnum.ACTIVE,
               **overrides) -> Group:
    fields = {
        'id': GroupId.new(),
        'name': name,
        'owner_kind': owner_kind,
        'owner_id': owner_id if owner_id is not None else uuid4(),
        'status': status,
        'created_at': NOW,
        'created_by': uuid4(),
    }
    fields.update(overrides)
    return Group(**fields)
