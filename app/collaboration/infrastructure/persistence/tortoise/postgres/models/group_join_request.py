from future_uuid import uuid7
from tortoise import fields

from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.core.infrastructure.persistence.tortoise.models import AuditableModel


class GroupJoinRequestModel(AuditableModel):
    """入组申请表。

    `active_key` 在 pending 时等于 `{group_id}:{user_id}`、终态为 NULL；唯一约束
    保证「一人一组同时只有一条待审批申请」（Postgres UNIQUE 允许多个 NULL）。
    """

    id = fields.UUIDField(primary_key=True, default=uuid7)
    group_id = fields.UUIDField()
    user_id = fields.UUIDField()
    message = fields.TextField(null=True)
    status = fields.CharEnumField(GroupJoinRequestStatusEnum, max_length=16)
    active_key = fields.CharField(max_length=128, null=True, unique=True)
    invalid_reason = fields.CharField(max_length=512, null=True)
    resolved_at = fields.DatetimeField(null=True)
    resolved_by = fields.UUIDField(null=True)

    class Meta:
        table = 'collaboration_group_join_request'
        indexes = (
            ('group_id', 'status'),
            ('user_id', 'created_at'),
        )
