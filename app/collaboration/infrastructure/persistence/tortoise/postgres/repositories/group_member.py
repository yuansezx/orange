"""GroupMember 仓储的 tortoise 实现。"""

from collections.abc import Sequence

from tortoise.exceptions import IntegrityError
from tortoise.functions import Count

from app.collaboration.domain.group_member.entities import GroupMember
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.shared.value_objects import GroupId, GroupMemberId
from app.collaboration.infrastructure.persistence.tortoise.postgres.models import (
    GroupMemberModel,
)
from app.contracts.iam import UserId
from app.core.exceptions import UniqueConstraintException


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
    return {
        'id': member.id.value,
        'group_id': member.group_id.value,
        'user_id': member.user_id.value,
        'role': member.role,
        'created_at': member.created_at,
        'created_by': member.created_by.value,
        'updated_at': member.updated_at,
        'updated_by': member.updated_by.value if member.updated_by is not None else None,
        'deleted_at': member.deleted_at,
        'deleted_by': member.deleted_by.value if member.deleted_by is not None else None,
    }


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

    async def get_by_group_and_user(self, group_id: GroupId, user_id: UserId, *,
                                    include_deleted: bool = False) -> GroupMember | None:
        qs = GroupMemberModel.filter(group_id=group_id.value, user_id=user_id.value)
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

    async def get_by_user_id(self, user_id: UserId, *,
                             include_deleted: bool = False) -> list[GroupMember]:
        qs = GroupMemberModel.filter(user_id=user_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def count_by_group_ids(
            self, group_ids: Sequence[GroupId]) -> dict[GroupId, int]:
        ids = [group_id.value for group_id in group_ids]
        if not ids:
            return {}
        rows = await (
            GroupMemberModel.filter(
                group_id__in=ids, deleted_at__isnull=True)
            .annotate(count=Count('id'))
            .group_by('group_id')
            .values('group_id', 'count')
        )
        return {
            GroupId(row['group_id']): row['count']
            for row in rows
        }
