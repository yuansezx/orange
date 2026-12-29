from datetime import UTC, datetime

from app.core.domain.units_of_work import InTransactionType
from app.iam.application.preference.dto import (
    DeletePreferencesIn,
    GetPreferencesIn,
    PreferenceOut,
    SetPreferenceIn,
)
from app.iam.domain.current_user.entities import CurrentUser
from app.iam.domain.preference.entities import (
    PREFERENCE_MAX_PER_USER,
    UserPreference,
)
from app.iam.domain.preference.exceptions import InvalidPreferenceKeyException
from app.iam.domain.preference.repositories import UserPreferenceRepository
from app.iam.domain.shared.value_objects import PreferenceId


class UserPreferenceApplicationService:
    """用户纯呈现偏好（哑 KV）：只按调用方 `user_id` 隔离读写，不解释值语义。

    不读 `User` 聚合 / 不入 `CurrentUser` 快照；写为 last-write-wins，
    不记审计（纯 UI 呈现数据，非业务判断依据）。

    容量语义（每用户 `max_per_user` 条）：不是拒绝配额，而是有界保留容量。
    新增 key 超限时在同事务内淘汰 `updated_at` 最旧的条目（静默回前端默认），
    用户永远可写入；覆盖已有 key 不占新容量。因此废弃的旧 key 无需发布侧清理，
    随写入自然挤出。注意：偏好可被淘汰，不能作为必须长期存在的数据使用。
    """

    def __init__(self, *, preference_repo: UserPreferenceRepository,
                 in_transaction: InTransactionType,
                 max_per_user: int = PREFERENCE_MAX_PER_USER) -> None:
        self.preference_repo = preference_repo
        self.in_transaction = in_transaction
        self.max_per_user = max_per_user

    async def list_mine(self, current_user: CurrentUser,
                        filters: GetPreferencesIn | None = None) -> list[PreferenceOut]:
        filters = filters or GetPreferencesIn()
        client = (UserPreference.normalize_client(filters.client)
                  if filters.client is not None else None)
        namespace = (UserPreference.normalize_namespace(filters.namespace)
                     if filters.namespace is not None else None)
        preferences = await self.preference_repo.get_all(
            current_user.user_id, client=client, namespace=namespace)
        return [PreferenceOut.from_entity(p) for p in preferences]

    async def set_value(self, data: SetPreferenceIn,
                        current_user: CurrentUser) -> PreferenceOut:
        client = UserPreference.normalize_client(data.client)
        namespace = UserPreference.normalize_namespace(data.namespace)
        key = UserPreference.normalize_key(data.key)
        value = UserPreference.normalize_value(data.value)

        async with self.in_transaction():
            existing = await self.preference_repo.get_by_key(
                current_user.user_id, client, namespace, key)
            now = datetime.now(UTC)
            if existing is not None:
                existing.change_value(value, now)
                saved = await self.preference_repo.update(existing)
            else:
                count = await self.preference_repo.count_by_user(current_user.user_id)
                overflow = count - self.max_per_user + 1
                if overflow > 0:
                    await self.preference_repo.delete_oldest_by_user(
                        current_user.user_id, overflow)
                saved = await self.preference_repo.create(UserPreference(
                    id=PreferenceId.new(),
                    user_id=current_user.user_id,
                    client=client,
                    namespace=namespace,
                    key=key,
                    value=value,
                    created_at=now,
                    updated_at=now,
                ))
        return PreferenceOut.from_entity(saved)

    async def reset(self, current_user: CurrentUser,
                    filters: DeletePreferencesIn | None = None) -> None:
        """物理删除匹配的偏好（幂等）；全部过滤条件省略 = 清空我的全部偏好。"""
        filters = filters or DeletePreferencesIn()
        client = (UserPreference.normalize_client(filters.client)
                  if filters.client is not None else None)
        namespace = (UserPreference.normalize_namespace(filters.namespace)
                     if filters.namespace is not None else None)
        key = (UserPreference.normalize_key(filters.key)
               if filters.key is not None else None)
        if key is not None and namespace is None:
            raise InvalidPreferenceKeyException(
                '按 key 清除偏好时必须同时指定 namespace')
        async with self.in_transaction():
            if key is not None and client is not None:
                await self.preference_repo.delete_by_key(
                    current_user.user_id, client, namespace, key)
            else:
                await self.preference_repo.delete_all(
                    current_user.user_id,
                    client=client, namespace=namespace, key=key)
