"""GroupResourceTransfer 仓储的 tortoise 实现。"""
from uuid import UUID

from tortoise.exceptions import IntegrityError
from tortoise.queryset import QuerySet

from app.collaboration.domain.group_resource_transfer.entities import (
    GroupResourceTransfer,
)
from app.collaboration.domain.group_resource_transfer.enums import (
    GroupResourceTransferStatusEnum,
)
from app.collaboration.domain.group_resource_transfer.repositories import (
    GroupResourceTransferRepository,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupResourceTransferId,
)
from app.collaboration.infrastructure.persistence.tortoise.postgres.models import (
    GroupResourceTransferModel,
)
from app.core.exceptions import UniqueConstraintException


def to_domain(m: GroupResourceTransferModel) -> GroupResourceTransfer:
    return GroupResourceTransfer(
        id=GroupResourceTransferId(m.id),
        module_code=m.module_code,
        resource_type=m.resource_type,
        resource_id=m.resource_id,
        source_group_id=GroupId(m.source_group_id),
        target_group_id=GroupId(m.target_group_id),
        description=m.description,
        status=m.status,
        active_key=m.active_key,
        invalid_reason=m.invalid_reason,
        resolved_at=m.resolved_at,
        resolved_by=m.resolved_by,
        created_at=m.created_at,
        created_by=m.created_by,
        updated_at=m.updated_at,
        updated_by=m.updated_by,
        deleted_at=m.deleted_at,
        deleted_by=m.deleted_by,
    )


def to_model_fields(request: GroupResourceTransfer) -> dict:
    return {
        'id': request.id.value,
        'module_code': request.module_code,
        'resource_type': request.resource_type,
        'resource_id': request.resource_id,
        'source_group_id': request.source_group_id.value,
        'target_group_id': request.target_group_id.value,
        'description': request.description,
        'status': request.status,
        'active_key': request.active_key,
        'invalid_reason': request.invalid_reason,
        'resolved_at': request.resolved_at,
        'resolved_by': (request.resolved_by.value
                        if request.resolved_by is not None else None),
        'created_at': request.created_at,
        'created_by': request.created_by.value,
        'updated_at': request.updated_at,
        'updated_by': request.updated_by.value if request.updated_by is not None else None,
        'deleted_at': request.deleted_at,
        'deleted_by': request.deleted_by.value if request.deleted_by is not None else None,
    }


def _filter_groups(qs: QuerySet, field: str,
                   group_ids: list[GroupId] | None) -> QuerySet:
    if group_ids is None:
        return qs
    return qs.filter(**{f'{field}__in': [group_id.value for group_id in group_ids]})


class GroupResourceTransferRepositoryTortoiseImpl(GroupResourceTransferRepository):

    async def get(self, entity_id: GroupResourceTransferId, *,
                  include_deleted: bool = False) -> GroupResourceTransfer | None:
        qs = GroupResourceTransferModel.filter(id=entity_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def create(self, entity: GroupResourceTransfer) -> GroupResourceTransfer:
        try:
            await GroupResourceTransferModel.create(**to_model_fields(entity))
        except IntegrityError as exc:
            raise UniqueConstraintException(
                '资源转移请求 active_key 唯一约束冲突') from exc
        return entity

    async def bulk_create(self, entities: list[GroupResourceTransfer]) -> None:
        if not entities:
            return
        await GroupResourceTransferModel.bulk_create(
            [GroupResourceTransferModel(**to_model_fields(e)) for e in entities])

    async def update(self, entity: GroupResourceTransfer) -> GroupResourceTransfer:
        fields = to_model_fields(entity)
        fields.pop('id')
        await GroupResourceTransferModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(
            self, entity_ids: GroupResourceTransferId
            | list[GroupResourceTransferId]) -> int:
        ids = ([i.value for i in entity_ids] if isinstance(entity_ids, list)
               else [entity_ids.value])
        return await GroupResourceTransferModel.filter(id__in=ids).delete()

    async def get_by_resource(
            self, module_code: str, resource_type: str, resource_id: UUID, *,
            status: GroupResourceTransferStatusEnum | None = None,
            include_deleted: bool = False) -> list[GroupResourceTransfer]:
        qs = GroupResourceTransferModel.filter(
            module_code=module_code,
            resource_type=resource_type,
            resource_id=resource_id,
        )
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        if status is not None:
            qs = qs.filter(status=status.value)
        models = await qs.order_by('-created_at')
        return [to_domain(m) for m in models]

    async def get_by_source_groups(
            self, group_ids: list[GroupId] | None, *,
            module_code: str | None = None,
            status: GroupResourceTransferStatusEnum | None = None,
            include_deleted: bool = False,
    ) -> list[GroupResourceTransfer]:
        qs = GroupResourceTransferModel.all()
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        qs = _filter_groups(qs, 'source_group_id', group_ids)
        if module_code:
            qs = qs.filter(module_code=module_code)
        if status is not None:
            qs = qs.filter(status=status.value)
        models = await qs.order_by('-created_at')
        return [to_domain(m) for m in models]

    async def get_by_target_groups(
            self, group_ids: list[GroupId] | None, *,
            module_code: str | None = None,
            status: GroupResourceTransferStatusEnum | None = None,
            include_deleted: bool = False,
    ) -> list[GroupResourceTransfer]:
        qs = GroupResourceTransferModel.all()
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        qs = _filter_groups(qs, 'target_group_id', group_ids)
        if module_code:
            qs = qs.filter(module_code=module_code)
        if status is not None:
            qs = qs.filter(status=status.value)
        models = await qs.order_by('-created_at')
        return [to_domain(m) for m in models]
