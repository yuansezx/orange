"""GroupRelation 仓储的 tortoise 实现。"""
from tortoise.exceptions import IntegrityError
from tortoise.expressions import Q

from app.core.exceptions import UniqueConstraintException
from app.collaboration.domain.group_relation.entities import GroupRelation
from app.collaboration.domain.group_relation.repositories import GroupRelationRepository
from app.collaboration.domain.shared.value_objects import GroupId, GroupRelationId
from app.collaboration.infrastructure.persistence.tortoise.postgres.models import (
    GroupRelationModel,
)


def to_domain(m: GroupRelationModel) -> GroupRelation:
    return GroupRelation(
        id=GroupRelationId(m.id),
        source_group_id=GroupId(m.source_group_id),
        target_group_id=GroupId(m.target_group_id),
        role=m.role,
        created_at=m.created_at,
        created_by=m.created_by,
        updated_at=m.updated_at,
        updated_by=m.updated_by,
        deleted_at=m.deleted_at,
        deleted_by=m.deleted_by,
    )


def to_model_fields(relation: GroupRelation) -> dict:
    return dict(
        id=relation.id.value,
        source_group_id=relation.source_group_id.value,
        target_group_id=relation.target_group_id.value,
        role=relation.role,
        created_at=relation.created_at,
        created_by=relation.created_by,
        updated_at=relation.updated_at,
        updated_by=relation.updated_by,
        deleted_at=relation.deleted_at,
        deleted_by=relation.deleted_by,
    )


class GroupRelationRepositoryTortoiseImpl(GroupRelationRepository):

    async def get(self, entity_id: GroupRelationId, *,
                  include_deleted: bool = False) -> GroupRelation | None:
        qs = GroupRelationModel.filter(id=entity_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def create(self, entity: GroupRelation) -> GroupRelation:
        try:
            await GroupRelationModel.create(**to_model_fields(entity))
        except IntegrityError as exc:
            raise UniqueConstraintException('关系 (source, target) 唯一约束冲突') from exc
        return entity

    async def bulk_create(self, entities: list[GroupRelation]) -> None:
        if not entities:
            return
        await GroupRelationModel.bulk_create(
            [GroupRelationModel(**to_model_fields(e)) for e in entities])

    async def update(self, entity: GroupRelation) -> GroupRelation:
        fields = to_model_fields(entity)
        fields.pop('id')
        await GroupRelationModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(self, entity_ids: GroupRelationId | list[GroupRelationId]) -> int:
        ids = ([i.value for i in entity_ids] if isinstance(entity_ids, list)
               else [entity_ids.value])
        return await GroupRelationModel.filter(id__in=ids).delete()

    async def get_by_source_and_target(self, source_group_id: GroupId,
                                       target_group_id: GroupId, *,
                                       include_deleted: bool = False
                                       ) -> GroupRelation | None:
        qs = GroupRelationModel.filter(
            source_group_id=source_group_id.value,
            target_group_id=target_group_id.value,
        )
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def get_by_source(self, source_group_id: GroupId, *,
                            include_deleted: bool = False) -> list[GroupRelation]:
        qs = GroupRelationModel.filter(source_group_id=source_group_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_target(self, target_group_id: GroupId, *,
                            include_deleted: bool = False) -> list[GroupRelation]:
        qs = GroupRelationModel.filter(target_group_id=target_group_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_targets(self, target_group_ids: list[GroupId], *,
                             include_deleted: bool = False) -> list[GroupRelation]:
        if not target_group_ids:
            return []
        qs = GroupRelationModel.filter(
            target_group_id__in=[g.value for g in target_group_ids])
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_sources(self, source_group_ids: list[GroupId], *,
                             include_deleted: bool = False) -> list[GroupRelation]:
        if not source_group_ids:
            return []
        qs = GroupRelationModel.filter(
            source_group_id__in=[g.value for g in source_group_ids])
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def hard_delete_by_group(self, group_id: GroupId) -> int:
        return await GroupRelationModel.filter(
            Q(source_group_id=group_id.value) | Q(target_group_id=group_id.value)
        ).delete()
