"""GroupJoinRequest 仓储的 tortoise 实现。

`active_key` 唯一索引保证同一 `(group, user)` 同时只有一条 pending。
"""
from tortoise.exceptions import IntegrityError

from app.collaboration.domain.group_join_request.entities import GroupJoinRequest
from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.collaboration.domain.group_join_request.repositories import (
    GroupJoinRequestRepository,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupJoinRequestId,
)
from app.collaboration.infrastructure.persistence.tortoise.postgres.models import (
    GroupJoinRequestModel,
)
from app.contracts.iam import UserId
from app.core.exceptions import UniqueConstraintException


def to_domain(m: GroupJoinRequestModel) -> GroupJoinRequest:
    return GroupJoinRequest(
        id=GroupJoinRequestId(m.id),
        group_id=GroupId(m.group_id),
        user_id=m.user_id,
        message=m.message,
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


def to_model_fields(request: GroupJoinRequest) -> dict:
    return {
        'id': request.id.value,
        'group_id': request.group_id.value,
        'user_id': request.user_id.value,
        'message': request.message,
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


class GroupJoinRequestRepositoryTortoiseImpl(GroupJoinRequestRepository):

    async def get(self, entity_id: GroupJoinRequestId, *,
                  include_deleted: bool = False) -> GroupJoinRequest | None:
        qs = GroupJoinRequestModel.filter(id=entity_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def create(self, entity: GroupJoinRequest) -> GroupJoinRequest:
        try:
            await GroupJoinRequestModel.create(**to_model_fields(entity))
        except IntegrityError as exc:
            raise UniqueConstraintException(
                '入组申请 (group, user) 活跃唯一约束冲突') from exc
        return entity

    async def bulk_create(self, entities: list[GroupJoinRequest]) -> None:
        if not entities:
            return
        await GroupJoinRequestModel.bulk_create(
            [GroupJoinRequestModel(**to_model_fields(e)) for e in entities])

    async def update(self, entity: GroupJoinRequest) -> GroupJoinRequest:
        fields = to_model_fields(entity)
        fields.pop('id')
        await GroupJoinRequestModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(
            self, entity_ids: GroupJoinRequestId | list[GroupJoinRequestId]
    ) -> int:
        ids = ([i.value for i in entity_ids] if isinstance(entity_ids, list)
               else [entity_ids.value])
        return await GroupJoinRequestModel.filter(id__in=ids).delete()

    async def get_by_group(self, group_id: GroupId, *,
                           status: GroupJoinRequestStatusEnum | None = None,
                           include_deleted: bool = False
                           ) -> list[GroupJoinRequest]:
        qs = GroupJoinRequestModel.filter(group_id=group_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        if status is not None:
            qs = qs.filter(status=status)
        models = await qs.order_by('-created_at')
        return [to_domain(m) for m in models]

    async def get_by_group_and_user(
            self, group_id: GroupId, user_id: UserId, *,
            status: GroupJoinRequestStatusEnum | None = None,
            include_deleted: bool = False
    ) -> list[GroupJoinRequest]:
        qs = GroupJoinRequestModel.filter(
            group_id=group_id.value, user_id=user_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        if status is not None:
            qs = qs.filter(status=status)
        models = await qs.order_by('-created_at')
        return [to_domain(m) for m in models]

    async def get_by_user(self, user_id: UserId, *,
                          status: GroupJoinRequestStatusEnum | None = None,
                          include_deleted: bool = False
                          ) -> list[GroupJoinRequest]:
        qs = GroupJoinRequestModel.filter(user_id=user_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        if status is not None:
            qs = qs.filter(status=status)
        models = await qs.order_by('-created_at')
        return [to_domain(m) for m in models]

    async def get_by_group_ids_and_user(
            self, group_ids: list[GroupId], user_id: UserId, *,
            status: GroupJoinRequestStatusEnum | None = None
    ) -> list[GroupJoinRequest]:
        if not group_ids:
            return []
        qs = GroupJoinRequestModel.filter(
            group_id__in=[group_id.value for group_id in group_ids],
            user_id=user_id.value,
            deleted_at__isnull=True,
        )
        if status is not None:
            qs = qs.filter(status=status)
        return [to_domain(m) for m in await qs]
