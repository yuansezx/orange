"""UserRoleAssignment 的 tortoise 仓储实现（含 领域 ↔ 表 映射）。"""
from app.iam.domain.shared.enums import StatusEnum
from app.iam.domain.shared.value_objects import RoleId, UserId, UserRoleId
from app.iam.domain.user_role_assignment.entities import UserRoleAssignment
from app.iam.domain.user_role_assignment.repositories import UserRoleRepository
from app.iam.infrastructure.persistence.tortoise.postgres.models import UserRoleAssignmentModel


def to_domain(m: UserRoleAssignmentModel) -> UserRoleAssignment:
    return UserRoleAssignment(
        id=UserRoleId(m.id),
        user_id=UserId(m.user_id),
        role_id=RoleId(m.role_id),
        status=m.status,
        created_at=m.created_at,
        created_by=UserId(m.created_by),
        updated_at=m.updated_at,
        updated_by=UserId(m.updated_by) if m.updated_by else None,
        deleted_at=m.deleted_at,
        deleted_by=UserId(m.deleted_by) if m.deleted_by else None,
    )


def to_model_fields(a: UserRoleAssignment) -> dict:
    """领域实体 → 表模型字段字典（必须覆盖所有列）。"""
    return {
        'id': a.id.value,
        'user_id': a.user_id.value,
        'role_id': a.role_id.value,
        'status': a.status,
        'created_at': a.created_at,
        'created_by': a.created_by.value,
        'updated_at': a.updated_at,
        'updated_by': a.updated_by.value if a.updated_by else None,
        'deleted_at': a.deleted_at,
        'deleted_by': a.deleted_by.value if a.deleted_by else None,
    }


class UserRoleRepositoryTortoiseImpl(UserRoleRepository):

    async def get(self, entity_id: UserRoleId, *,
                  include_deleted: bool = False) -> UserRoleAssignment | None:
        qs = UserRoleAssignmentModel.filter(id=entity_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        m = await qs.first()
        return to_domain(m) if m else None

    async def create(self, entity: UserRoleAssignment) -> UserRoleAssignment:
        m = await UserRoleAssignmentModel.create(**to_model_fields(entity))
        return to_domain(m)

    async def bulk_create(self, entities: list[UserRoleAssignment]) -> list[UserRoleAssignment]:
        models = [UserRoleAssignmentModel(**to_model_fields(e)) for e in entities]
        await UserRoleAssignmentModel.bulk_create(models)
        return [to_domain(m) for m in models]

    async def update(self, entity: UserRoleAssignment) -> UserRoleAssignment:
        fields = to_model_fields(entity)
        fields.pop('id')  # 主键不参与更新
        await UserRoleAssignmentModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(self, entity_ids: UserRoleId | list[UserRoleId]) -> int:
        ids = [i.value for i in entity_ids] if isinstance(entity_ids, list) else [entity_ids.value]
        return await UserRoleAssignmentModel.filter(id__in=ids).delete()

    async def get_by_user_id(self, user_id: UserId, include_deleted: bool = False) -> list[UserRoleAssignment]:
        qs = UserRoleAssignmentModel.filter(user_id=user_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        models = await qs
        return [to_domain(m) for m in models]

    async def get_by_user_and_roles(self, user_id: UserId, role_ids: list[RoleId] | set[RoleId],
                                    include_deleted: bool = False) -> list[UserRoleAssignment]:
        ids = [r.value for r in role_ids]
        if not ids:
            return []
        qs = UserRoleAssignmentModel.filter(user_id=user_id.value, role_id__in=ids)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_role_and_users(self, role_id: RoleId, user_ids: list[UserId] | set[UserId],
                                    include_deleted: bool = False) -> list[UserRoleAssignment]:
        ids = [u.value for u in user_ids]
        if not ids:
            return []
        qs = UserRoleAssignmentModel.filter(role_id=role_id.value, user_id__in=ids)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_user_ids_by_role(self, role_id: RoleId) -> list[UserId]:
        rows = await UserRoleAssignmentModel.filter(
            role_id=role_id.value, status=StatusEnum.ACTIVE, deleted_at__isnull=True
        ).values_list('user_id', flat=True)
        return [UserId(u) for u in rows]

    async def get_assigned_user_ids(self, role_id: RoleId, user_ids: list[UserId]) -> set[UserId]:
        if not user_ids:
            return set()
        rows = await UserRoleAssignmentModel.filter(
            role_id=role_id.value,
            user_id__in=[u.value for u in user_ids],
            deleted_at__isnull=True,
        ).values_list('user_id', flat=True)
        return {UserId(u) for u in rows}

    async def get_assignment_status_map(self, role_id: RoleId) -> dict[UserId, StatusEnum]:
        rows = await UserRoleAssignmentModel.filter(
            role_id=role_id.value, deleted_at__isnull=True
        ).values_list('user_id', 'status')
        return {UserId(user_id): status for user_id, status in rows}

    async def hard_delete_by_user(self, user_id: UserId) -> int:
        return await UserRoleAssignmentModel.filter(user_id=user_id.value).delete()

    async def hard_delete_by_role(self, role_id: RoleId) -> int:
        return await UserRoleAssignmentModel.filter(role_id=role_id.value).delete()
