from future_uuid import uuid7
from tortoise import fields

from app.collaboration.domain.group_relation_request.enums import (
    GroupRelationRequestDirectionEnum,
    GroupRelationRequestStatusEnum,
)
from app.collaboration.domain.shared.enums import GroupRelationRoleEnum
from app.core.infrastructure.persistence.tortoise.models import AuditableModel


class GroupRelationRequestModel(AuditableModel):
    """组参与关系请求表。

    同一组对允许**多个活跃请求**；一个通过后由应用层把其余活跃请求置为
    `invalidated`，因此不再需要活跃唯一槽。
    """

    id = fields.UUIDField(primary_key=True, default=uuid7)
    source_group_id = fields.UUIDField()
    target_group_id = fields.UUIDField()
    direction = fields.CharEnumField(GroupRelationRequestDirectionEnum, max_length=16)
    proposed_role = fields.CharEnumField(GroupRelationRoleEnum, max_length=32)
    description = fields.TextField(null=True)
    status = fields.CharEnumField(GroupRelationRequestStatusEnum, max_length=16)
    auto_approved = fields.BooleanField(default=False)

    return_reason = fields.TextField(null=True)
    returned_at = fields.DatetimeField(null=True)
    returned_by = fields.UUIDField(null=True)
    invalid_reason = fields.TextField(null=True)
    resolved_at = fields.DatetimeField(null=True)
    resolved_by = fields.UUIDField(null=True)

    class Meta:
        table = 'collaboration_group_relation_request'
        indexes = (
            ('source_group_id', 'created_at'),
            ('target_group_id', 'created_at'),
            ('status',),
        )
