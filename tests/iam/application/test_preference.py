import pytest

from app.iam.application.preference.dto import (
    DeletePreferencesIn,
    GetPreferencesIn,
    SetPreferenceIn,
)
from app.iam.application.preference.services import UserPreferenceApplicationService
from app.iam.domain.current_user.entities import CurrentUser
from app.iam.domain.preference.exceptions import InvalidPreferenceKeyException
from app.iam.domain.shared.value_objects import DataScopeSpec, UserId
from app.iam.domain.user.enums import UserTypeEnum
from tests.factories import NOW, make_preference
from tests.fakes import FakeUserPreferenceRepository, fake_transaction


def make_user(user_id: UserId | None = None) -> CurrentUser:
    uid = user_id or UserId.new()
    return CurrentUser(
        user_id=uid,
        username='user1',
        nickname='user1',
        user_type=UserTypeEnum.ADMIN_CREATED,
        data_scope_spec=DataScopeSpec.own(uid),
        dept=None,
    )


def make_service(repo: FakeUserPreferenceRepository, *,
                 max_per_user: int = 500) -> UserPreferenceApplicationService:
    return UserPreferenceApplicationService(
        preference_repo=repo,
        in_transaction=fake_transaction,
        max_per_user=max_per_user,
    )


async def test_set_creates_then_overwrites_same_key() -> None:
    repo = FakeUserPreferenceRepository()
    service = make_service(repo)
    user = make_user()

    created = await service.set_value(
        SetPreferenceIn(client='web', namespace='iam.user-list', key='pageSize', value=20),
        user)
    assert created.value == 20
    assert len(repo.rows) == 1

    updated = await service.set_value(
        SetPreferenceIn(client='web', namespace='iam.user-list', key='pageSize', value=50),
        user)
    assert updated.value == 50
    assert updated.created_at == created.created_at
    assert updated.updated_at >= created.updated_at
    assert len(repo.rows) == 1


async def test_preferences_are_isolated_by_user_and_filterable() -> None:
    repo = FakeUserPreferenceRepository()
    service = make_service(repo)
    user_a, user_b = make_user(), make_user()

    await service.set_value(
        SetPreferenceIn(client='web', namespace='ns1', key='k1', value={'w': 1}), user_a)
    await service.set_value(
        SetPreferenceIn(client='web', namespace='ns2', key='k2', value=True), user_a)
    await service.set_value(
        SetPreferenceIn(client='app', namespace='ns1', key='k1', value='a'), user_a)
    await service.set_value(
        SetPreferenceIn(client='web', namespace='ns1', key='k1', value='b'), user_b)

    all_mine = await service.list_mine(user_a)
    assert [(p.client, p.namespace, p.key, p.value) for p in all_mine] == [
        ('app', 'ns1', 'k1', 'a'),
        ('web', 'ns1', 'k1', {'w': 1}),
        ('web', 'ns2', 'k2', True),
    ]
    filtered = await service.list_mine(user_a, GetPreferencesIn(client='web', namespace='ns1'))
    assert [(p.key, p.value) for p in filtered] == [('k1', {'w': 1})]

    other = await service.list_mine(user_b, GetPreferencesIn(client='web', namespace='ns1'))
    assert [(p.key, p.value) for p in other] == [('k1', 'b')]


async def test_capacity_evicts_oldest_on_new_key_and_allows_overwrite() -> None:
    user = make_user()
    other = make_user()
    repo = FakeUserPreferenceRepository([
        make_preference(client='web', namespace='ns', key='oldest',
                        value=1, user_id=user.user_id,
                        updated_at=NOW.replace(month=1)),
        make_preference(client='web', namespace='ns', key='newer',
                        value=2, user_id=user.user_id,
                        updated_at=NOW.replace(month=2)),
        # 其他用户的旧记录不参与本用户的淘汰
        make_preference(client='web', namespace='ns', key='oldest',
                        value=9, user_id=other.user_id,
                        updated_at=NOW.replace(month=1)),
    ])
    service = make_service(repo, max_per_user=2)

    # 覆盖已有 key：不占新容量、不触发淘汰
    overwritten = await service.set_value(
        SetPreferenceIn(client='web', namespace='ns', key='newer', value=20), user)
    assert overwritten.value == 20
    assert len(await service.list_mine(user)) == 2

    # 新增 key 超限：淘汰 updated_at 最旧的 oldest，静默成功（不再 409）
    created = await service.set_value(
        SetPreferenceIn(client='web', namespace='ns', key='fresh', value=3), user)
    assert created.value == 3
    keys = [p.key for p in await service.list_mine(user)]
    assert keys == ['fresh', 'newer']
    assert [p.key for p in await service.list_mine(other)] == ['oldest']


async def test_capacity_trims_multiple_overflow_rows() -> None:
    user = make_user()
    repo = FakeUserPreferenceRepository([
        make_preference(client='web', namespace='ns', key='k1', value=1,
                        user_id=user.user_id, updated_at=NOW.replace(month=1)),
        make_preference(client='web', namespace='ns', key='k2', value=2,
                        user_id=user.user_id, updated_at=NOW.replace(month=2)),
        make_preference(client='web', namespace='ns', key='k3', value=3,
                        user_id=user.user_id, updated_at=NOW.replace(month=3)),
    ])
    service = make_service(repo, max_per_user=2)

    await service.set_value(
        SetPreferenceIn(client='web', namespace='ns', key='k4', value=4), user)

    # 3 条已有 + 1 条新增 - 容量 2 = 淘汰 2 条（k1 / k2）
    assert sorted(p.key for p in await service.list_mine(user)) == ['k3', 'k4']


async def test_reset_respects_filters_and_is_physical() -> None:
    user = make_user()
    other = make_user()
    repo = FakeUserPreferenceRepository([
        make_preference(client='web', namespace='ns1', key='k1', value=1, user_id=user.user_id),
        make_preference(client='web', namespace='ns1', key='k2', value=2, user_id=user.user_id),
        make_preference(client='web', namespace='ns2', key='k1', value=3, user_id=user.user_id),
        make_preference(client='app', namespace='ns1', key='k1', value=4, user_id=user.user_id),
        make_preference(client='web', namespace='ns1', key='k1', value=5, user_id=other.user_id),
    ])
    service = make_service(repo)

    await service.reset(user, DeletePreferencesIn(
        client='web', namespace='ns1', key='k1'))
    assert len(await service.list_mine(user, GetPreferencesIn(client='web', namespace='ns1'))) == 1

    await service.reset(user, DeletePreferencesIn(client='web'))
    assert {p.client for p in await service.list_mine(user)} == {'app'}

    await service.reset(user)
    assert await service.list_mine(user) == []
    assert len(await service.list_mine(other)) == 1  # 不触及其他用户


async def test_reset_by_key_requires_namespace() -> None:
    service = make_service(FakeUserPreferenceRepository())
    with pytest.raises(InvalidPreferenceKeyException):
        await service.reset(make_user(), DeletePreferencesIn(client='web', key='k1'))
