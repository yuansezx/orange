"""GroupResource 索引仓储的 tortoise 实现。"""
from uuid import UUID

from tortoise.functions import Count

from app.collaboration.domain.group_resource.entities import GroupResource
from app.collaboration.domain.group_resource.repositories import GroupResourceRepository
from app.collaboration.domain.shared.value_objects import GroupId, GroupResourceId
from app.collaboration.infrastructure.persistence.tortoise.postgres.models import (
    GroupResourceModel,
)
from app.core.utils.schemas import PageResult


def to_domain(m: GroupResourceModel) -> GroupResource:
    return GroupResource(
        id=GroupResourceId(m.id),
        group_id=GroupId(m.group_id),
        module_code=m.module_code,
        resource_type=m.resource_type,
        resource_id=m.resource_id,
        resource_created_at=m.resource_created_at,
        created_at=m.created_at,
        created_by=m.created_by,
        updated_at=m.updated_at,
        updated_by=m.updated_by,
        deleted_at=m.deleted_at,
        deleted_by=m.deleted_by,
    )


def to_model_fields(resource: GroupResource) -> dict:
    return {
        'id': resource.id.value,
        'group_id': resource.group_id.value,
        'module_code': resource.module_code,
        'resource_type': resource.resource_type,
        'resource_id': resource.resource_id,
        'resource_created_at': resource.resource_created_at,
        'created_at': resource.created_at,
        'created_by': resource.created_by.value,
        'updated_at': resource.updated_at,
        'updated_by': resource.updated_by.value if resource.updated_by is not None else None,
        'deleted_at': resource.deleted_at,
        'deleted_by': resource.deleted_by.value if resource.deleted_by is not None else None,
    }


class GroupResourceRepositoryTortoiseImpl(GroupResourceRepository):

    async def get(self, entity_id: GroupResourceId, *,
                  include_deleted: bool = False) -> GroupResource | None:
        qs = GroupResourceModel.filter(id=entity_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def create(self, entity: GroupResource) -> GroupResource:
        await GroupResourceModel.create(**to_model_fields(entity))
        return entity

    async def bulk_create(self, entities: list[GroupResource]) -> None:
        if not entities:
            return
        await GroupResourceModel.bulk_create(
            [GroupResourceModel(**to_model_fields(e)) for e in entities])

    async def update(self, entity: GroupResource) -> GroupResource:
        fields = to_model_fields(entity)
        fields.pop('id')
        await GroupResourceModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(
            self, entity_ids: GroupResourceId | list[GroupResourceId]) -> int:
        ids = ([i.value for i in entity_ids] if isinstance(entity_ids, list)
               else [entity_ids.value])
        return await GroupResourceModel.filter(id__in=ids).delete()

    async def get_by_group_id(self, group_id: GroupId, *,
                              include_deleted: bool = False) -> list[GroupResource]:
        qs = GroupResourceModel.filter(group_id=group_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_ref(self, module_code: str, resource_type: str,
                         resource_id: UUID, *,
                         include_deleted: bool = False) -> GroupResource | None:
        qs = GroupResourceModel.filter(
            module_code=module_code,
            resource_type=resource_type,
            resource_id=resource_id,
        )
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def search_by_group(self, group_id: GroupId, *, page: int, page_size: int,
                              module_code: str | None = None) -> PageResult[GroupResource]:
        qs = GroupResourceModel.filter(
            group_id=group_id.value, deleted_at__isnull=True)
        if module_code:
            qs = qs.filter(module_code=module_code)

        total = await qs.count()
        models = await qs.order_by('-resource_created_at', '-id') \
            .offset((page - 1) * page_size).limit(page_size)
        return PageResult(
            page=page,
            page_size=page_size,
            total=total,
            data=[to_domain(m) for m in models],
        )

    async def count_by_module(self, group_id: GroupId) -> dict[str, int]:
        rows = await GroupResourceModel.filter(
            group_id=group_id.value, deleted_at__isnull=True,
        ).group_by('module_code').annotate(count=Count('id')) \
            .values('module_code', 'count')
        return {row['module_code']: row['count'] for row in rows}
