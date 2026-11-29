"""GroupMember 仓储的 tortoise 实现。"""
from uuid import UUID

from tortoise.exceptions import IntegrityError

from app.core.exceptions import UniqueConstraintException
from app.collaboration.domain.group_member.entities import GroupMember
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.shared.value_objects import GroupId, GroupMemberId
from app.collaboration.infrastructure.persistence.tortoise.postgres.models import (
    GroupMemberModel,
)


def to_domain(m: GroupMemberModel) -> GroupMember:
    return GroupMember(
        id=GroupMemberId(m.id),
        group_id=GroupId(m.group_id),
        user_id=m.user_id,
        role=m.role,
        created_at=m.created_at,
        created_by=m.created_by,
        updated_at=m.updated_at,
        updated_by=m.updated_by,
        deleted_at=m.deleted_at,
        deleted_by=m.deleted_by,
    )


def to_model_fields(member: GroupMember) -> dict:
    return dict(
        id=member.id.value,
        group_id=member.group_id.value,
        user_id=member.user_id,
        role=member.role,
        created_at=member.created_at,
        created_by=member.created_by,
        updated_at=member.updated_at,
        updated_by=member.updated_by,
        deleted_at=member.deleted_at,
        deleted_by=member.deleted_by,
    )


class GroupMemberRepositoryTortoiseImpl(GroupMemberRepository):

    async def get(self, entity_id: GroupMemberId, *,
                  include_deleted: bool = False) -> GroupMember | None:
        qs = GroupMemberModel.filter(id=entity_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def create(self, entity: GroupMember) -> GroupMember:
        try:
            await GroupMemberModel.create(**to_model_fields(entity))
        except IntegrityError as exc:
            raise UniqueConstraintException('成员 (group, user) 唯一约束冲突') from exc
        return entity

    async def bulk_create(self, entities: list[GroupMember]) -> None:
        if not entities:
            return
        await GroupMemberModel.bulk_create(
            [GroupMemberModel(**to_model_fields(e)) for e in entities])

    async def update(self, entity: GroupMember) -> GroupMember:
        fields = to_model_fields(entity)
        fields.pop('id')
        await GroupMemberModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(self, entity_ids: GroupMemberId | list[GroupMemberId]) -> int:
        ids = ([i.value for i in entity_ids] if isinstance(entity_ids, list)
               else [entity_ids.value])
        return await GroupMemberModel.filter(id__in=ids).delete()

    async def get_by_group_and_user(self, group_id: GroupId, user_id: UUID, *,
                                    include_deleted: bool = False) -> GroupMember | None:
        qs = GroupMemberModel.filter(group_id=group_id.value, user_id=user_id)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def get_by_group_id(self, group_id: GroupId, *,
                              include_deleted: bool = False) -> list[GroupMember]:
        qs = GroupMemberModel.filter(group_id=group_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_group_ids(self, group_ids: list[GroupId], *,
                               include_deleted: bool = False) -> list[GroupMember]:
        if not group_ids:
            return []
        qs = GroupMemberModel.filter(group_id__in=[g.value for g in group_ids])
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_user_id(self, user_id: UUID, *,
                             include_deleted: bool = False) -> list[GroupMember]:
        qs = GroupMemberModel.filter(user_id=user_id)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_group_and_users(self, group_id: GroupId, user_ids: list[UUID], *,
                                     include_deleted: bool = False) -> list[GroupMember]:
        if not user_ids:
            return []
        qs = GroupMemberModel.filter(
            group_id=group_id.value, user_id__in=list(user_ids))
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def hard_delete_by_group(self, group_id: GroupId) -> int:
        return await GroupMemberModel.filter(group_id=group_id.value).delete()

    async def hard_delete_by_user(self, user_id: UUID) -> int:
        return await GroupMemberModel.filter(user_id=user_id).delete()
