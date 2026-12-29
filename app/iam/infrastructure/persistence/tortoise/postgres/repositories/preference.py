"""UserPreference 的 tortoise 仓储实现（含 领域 ↔ 表 映射）。"""
from app.iam.domain.preference.entities import UserPreference
from app.iam.domain.preference.repositories import UserPreferenceRepository
from app.iam.domain.shared.value_objects import PreferenceId, UserId
from app.iam.infrastructure.persistence.tortoise.postgres.models import UserPreferenceModel


def to_domain(m: UserPreferenceModel) -> UserPreference:
    return UserPreference(
        id=PreferenceId(m.id),
        user_id=UserId(m.user_id),
        client=m.client,
        namespace=m.namespace,
        key=m.key,
        value=m.value,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def to_model_fields(p: UserPreference) -> dict:
    return {
        'id': p.id.value,
        'user_id': p.user_id.value,
        'client': p.client,
        'namespace': p.namespace,
        'key': p.key,
        'value': p.value,
        'created_at': p.created_at,
        'updated_at': p.updated_at,
    }


class UserPreferenceRepositoryTortoiseImpl(UserPreferenceRepository):

    async def get(self, entity_id: PreferenceId, *,
                  include_deleted: bool = False) -> UserPreference | None:
        m = await UserPreferenceModel.filter(id=entity_id.value).first()
        return to_domain(m) if m else None

    async def create(self, entity: UserPreference) -> UserPreference:
        fields = to_model_fields(entity)
        value = fields.pop('value')
        # value 不能在构造时作为 kwarg 传入（Model.__init__ 会把 Python 值当 JSON 文本解码）
        m = UserPreferenceModel(**fields)
        m.value = value
        await m.save()
        return to_domain(m)

    async def bulk_create(self, entities: list[UserPreference]) -> list[UserPreference]:
        models: list[UserPreferenceModel] = []
        for e in entities:
            fields = to_model_fields(e)
            value = fields.pop('value')
            m = UserPreferenceModel(**fields)
            m.value = value
            models.append(m)
        await UserPreferenceModel.bulk_create(models)
        return [to_domain(m) for m in models]

    async def update(self, entity: UserPreference) -> UserPreference:
        fields = to_model_fields(entity)
        fields.pop('id')
        await UserPreferenceModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(self, entity_ids: PreferenceId | list[PreferenceId]) -> int:
        ids = [i.value for i in entity_ids] if isinstance(entity_ids, list) else [entity_ids.value]
        return await UserPreferenceModel.filter(id__in=ids).delete()

    async def get_by_key(self, user_id: UserId, client: str,
                         namespace: str, key: str) -> UserPreference | None:
        m = await UserPreferenceModel.filter(
            user_id=user_id.value, client=client,
            namespace=namespace, key=key).first()
        return to_domain(m) if m else None

    async def get_all(self, user_id: UserId, *, client: str | None = None,
                      namespace: str | None = None) -> list[UserPreference]:
        qs = UserPreferenceModel.filter(user_id=user_id.value)
        if client is not None:
            qs = qs.filter(client=client)
        if namespace is not None:
            qs = qs.filter(namespace=namespace)
        models = await qs.order_by('client', 'namespace', 'key')
        return [to_domain(m) for m in models]

    async def count_by_user(self, user_id: UserId) -> int:
        return await UserPreferenceModel.filter(user_id=user_id.value).count()

    async def delete_oldest_by_user(self, user_id: UserId, limit: int) -> int:
        if limit <= 0:
            return 0
        oldest = await UserPreferenceModel.filter(
            user_id=user_id.value).order_by('updated_at', 'id').limit(limit)
        ids = [m.id for m in oldest]
        if not ids:
            return 0
        return await UserPreferenceModel.filter(id__in=ids).delete()

    async def delete_by_key(self, user_id: UserId, client: str,
                            namespace: str, key: str) -> int:
        return await UserPreferenceModel.filter(
            user_id=user_id.value, client=client,
            namespace=namespace, key=key).delete()

    async def delete_all(self, user_id: UserId, *, client: str | None = None,
                         namespace: str | None = None, key: str | None = None) -> int:
        qs = UserPreferenceModel.filter(user_id=user_id.value)
        if client is not None:
            qs = qs.filter(client=client)
        if namespace is not None:
            qs = qs.filter(namespace=namespace)
        if key is not None:
            qs = qs.filter(key=key)
        return await qs.delete()

    async def hard_delete_by_user(self, user_id: UserId) -> int:
        return await UserPreferenceModel.filter(user_id=user_id.value).delete()
