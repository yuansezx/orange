from future_uuid import uuid7
from tortoise import fields

from app.core.infrastructure.persistence.tortoise.models import AuditableModel
from app.collaboration.domain.group_resource_share.enums import (
    ResourceShareTargetKindEnum,
)


class GroupResourceShareModel(AuditableModel):
    """资源共享表（viewer_user / viewer_group 的 DB 事实）。"""

    id = fields.UUIDField(primary_key=True, default=uuid7)
    module_code = fields.CharField(max_length=64)
    resource_type = fields.CharField(max_length=64)
    resource_id = fields.UUIDField()
    target_kind = fields.CharEnumField(ResourceShareTargetKindEnum, max_length=16)
    target_id = fields.UUIDField()

    class Meta:
        table = 'collaboration_group_resource_share'
        unique_together = (
            ('module_code', 'resource_type', 'resource_id', 'target_kind', 'target_id'),
        )
        indexes = (
            ('module_code', 'resource_type', 'resource_id', 'deleted_at'),
        )
