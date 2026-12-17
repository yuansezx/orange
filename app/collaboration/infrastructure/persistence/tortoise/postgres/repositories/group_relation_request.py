"""GroupRelationRequest 仓储的 tortoise 实现。

同一组对允许多个活跃请求；无活跃唯一约束。
"""
from app.collaboration.domain.group_relation_request.entities import GroupRelationRequest
from app.collaboration.domain.group_relation_request.enums import (
    GroupRelationRequestStatusEnum,
)
from app.collaboration.domain.group_relation_request.repositories import (
    GroupRelationRequestRepository,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupRelationRequestId,
)
from app.collaboration.infrastructure.persistence.tortoise.postgres.models import (
    GroupRelationRequestModel,
)

_ACTIVE_STATUSES = [
    GroupRelationRequestStatusEnum.PENDING.value,
    GroupRelationRequestStatusEnum.RETURNED.value,
]


def to_domain(m: GroupRelationRequestModel) -> GroupRelationRequest:
    return GroupRelationRequest(
        id=GroupRelationRequestId(m.id),
        source_group_id=GroupId(m.source_group_id),
        target_group_id=GroupId(m.target_group_id),
        direction=m.direction,
        proposed_role=m.proposed_role,
        description=m.description,
        status=m.status,
        return_reason=m.return_reason,
        returned_at=m.returned_at,
        returned_by=m.returned_by,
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


def to_model_fields(request: GroupRelationRequest) -> dict:
    return {
        'id': request.id.value,
        'source_group_id': request.source_group_id.value,
        'target_group_id': request.target_group_id.value,
        'direction': request.direction,
        'proposed_role': request.proposed_role,
        'description': request.description,
        'status': request.status,
        'return_reason': request.return_reason,
        'returned_at': request.returned_at,
        'returned_by': (request.returned_by.value
                        if request.returned_by is not None else None),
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


class GroupRelationRequestRepositoryTortoiseImpl(GroupRelationRequestRepository):

    async def get(self, entity_id: GroupRelationRequestId, *,
                  include_deleted: bool = False) -> GroupRelationRequest | None:
        qs = GroupRelationRequestModel.filter(id=entity_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def create(self, entity: GroupRelationRequest) -> GroupRelationRequest:
        await GroupRelationRequestModel.create(**to_model_fields(entity))
        return entity

    async def bulk_create(self, entities: list[GroupRelationRequest]) -> None:
        if not entities:
            return
        await GroupRelationRequestModel.bulk_create(
            [GroupRelationRequestModel(**to_model_fields(e)) for e in entities])

    async def update(self, entity: GroupRelationRequest) -> GroupRelationRequest:
        fields = to_model_fields(entity)
        fields.pop('id')
        await GroupRelationRequestModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(self,
                          entity_ids: GroupRelationRequestId | list[GroupRelationRequestId]
                          ) -> int:
        ids = ([i.value for i in entity_ids] if isinstance(entity_ids, list)
               else [entity_ids.value])
        return await GroupRelationRequestModel.filter(id__in=ids).delete()

    async def get_by_pair(self, source_group_id: GroupId,
                          target_group_id: GroupId, *,
                          active_only: bool = False,
                          include_deleted: bool = False
                          ) -> list[GroupRelationRequest]:
        qs = GroupRelationRequestModel.filter(
            source_group_id=source_group_id.value,
            target_group_id=target_group_id.value,
        )
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        if active_only:
            qs = qs.filter(status__in=_ACTIVE_STATUSES)
        models = await qs.order_by('-created_at')
        return [to_domain(m) for m in models]

    async def get_by_source(self, source_group_id: GroupId, *,
                            active_only: bool = False,
                            include_deleted: bool = False
                            ) -> list[GroupRelationRequest]:
        qs = GroupRelationRequestModel.filter(
            source_group_id=source_group_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        if active_only:
            qs = qs.filter(status__in=_ACTIVE_STATUSES)
        models = await qs.order_by('-created_at')
        return [to_domain(m) for m in models]

    async def get_by_target(self, target_group_id: GroupId, *,
                            active_only: bool = False,
                            include_deleted: bool = False
                            ) -> list[GroupRelationRequest]:
        qs = GroupRelationRequestModel.filter(
            target_group_id=target_group_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        if active_only:
            qs = qs.filter(status__in=_ACTIVE_STATUSES)
        models = await qs.order_by('-created_at')
        return [to_domain(m) for m in models]
