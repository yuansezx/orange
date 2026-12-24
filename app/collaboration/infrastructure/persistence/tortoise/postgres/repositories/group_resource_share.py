"""GroupResourceShare 仓储的 tortoise 实现。"""
from uuid import UUID

from tortoise.exceptions import IntegrityError

from app.collaboration.domain.group_resource_share.entities import GroupResourceShare
from app.collaboration.domain.group_resource_share.enums import (
    ResourceShareTargetKindEnum,
)
from app.collaboration.domain.group_resource_share.repositories import (
    GroupResourceShareRepository,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupResourceShareId,
)
from app.collaboration.infrastructure.persistence.tortoise.postgres.models import (
    GroupResourceShareModel,
)
from app.contracts.iam import UserId
from app.core.exceptions import UniqueConstraintException


def to_domain(m: GroupResourceShareModel) -> GroupResourceShare:
    return GroupResourceShare(
        id=GroupResourceShareId(m.id),
        module_code=m.module_code,
        resource_type=m.resource_type,
        resource_id=m.resource_id,
        target_kind=m.target_kind,
        target_id=m.target_id,
        created_at=m.created_at,
        created_by=m.created_by,
        updated_at=m.updated_at,
        updated_by=m.updated_by,
        deleted_at=m.deleted_at,
        deleted_by=m.deleted_by,
    )


def to_model_fields(share: GroupResourceShare) -> dict:
    return {
        'id': share.id.value,
        'module_code': share.module_code,
        'resource_type': share.resource_type,
        'resource_id': share.resource_id,
        'target_kind': share.target_kind,
        'target_id': share.target_id,
        'created_at': share.created_at,
        'created_by': share.created_by.value,
        'updated_at': share.updated_at,
        'updated_by': share.updated_by.value if share.updated_by is not None else None,
        'deleted_at': share.deleted_at,
        'deleted_by': share.deleted_by.value if share.deleted_by is not None else None,
    }


class GroupResourceShareRepositoryTortoiseImpl(GroupResourceShareRepository):

    async def get(self, entity_id: GroupResourceShareId, *,
                  include_deleted: bool = False) -> GroupResourceShare | None:
        qs = GroupResourceShareModel.filter(id=entity_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def create(self, entity: GroupResourceShare) -> GroupResourceShare:
        try:
            await GroupResourceShareModel.create(**to_model_fields(entity))
        except IntegrityError as exc:
            raise UniqueConstraintException(
                '资源共享 (resource, target) 唯一约束冲突') from exc
        return entity

    async def bulk_create(self, entities: list[GroupResourceShare]) -> None:
        if not entities:
            return
        await GroupResourceShareModel.bulk_create(
            [GroupResourceShareModel(**to_model_fields(e)) for e in entities])

    async def update(self, entity: GroupResourceShare) -> GroupResourceShare:
        fields = to_model_fields(entity)
        fields.pop('id')
        await GroupResourceShareModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(
            self, entity_ids: GroupResourceShareId | list[GroupResourceShareId]
    ) -> int:
        ids = ([i.value for i in entity_ids] if isinstance(entity_ids, list)
               else [entity_ids.value])
        return await GroupResourceShareModel.filter(id__in=ids).delete()

    async def get_by_target(
            self, module_code: str, resource_type: str, resource_id: UUID,
            target_kind: ResourceShareTargetKindEnum, target_id: UUID, *,
            include_deleted: bool = False) -> GroupResourceShare | None:
        qs = GroupResourceShareModel.filter(
            module_code=module_code,
            resource_type=resource_type,
            resource_id=resource_id,
            target_kind=target_kind,
            target_id=target_id,
        )
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def get_by_target_group(
            self, group_id: GroupId, *,
            include_deleted: bool = False) -> list[GroupResourceShare]:
        qs = GroupResourceShareModel.filter(
            target_kind=ResourceShareTargetKindEnum.GROUP,
            target_id=group_id.value,
        )
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_target_user(
            self, user_id: UserId, *,
            include_deleted: bool = False) -> list[GroupResourceShare]:
        qs = GroupResourceShareModel.filter(
            target_kind=ResourceShareTargetKindEnum.USER,
            target_id=user_id.value,
        )
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_resource(
            self, module_code: str, resource_type: str, resource_id: UUID, *,
            include_deleted: bool = False) -> list[GroupResourceShare]:
        qs = GroupResourceShareModel.filter(
            module_code=module_code,
            resource_type=resource_type,
            resource_id=resource_id,
        )
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        models = await qs.order_by('created_at')
        return [to_domain(m) for m in models]
