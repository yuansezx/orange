from future_uuid import uuid7
from tortoise import fields

from app.core.infrastructure.persistence.tortoise.models import AuditableModel


class GroupResourceModel(AuditableModel):
    """组资源索引表（模块写入的薄投影；权威记录仍在模块）。"""

    id = fields.UUIDField(primary_key=True, default=uuid7)
    group_id = fields.UUIDField()
    module_code = fields.CharField(max_length=64)
    resource_type = fields.CharField(max_length=64)
    resource_id = fields.UUIDField()
    name = fields.CharField(max_length=255)
    resource_created_at = fields.DatetimeField()

    class Meta:
        table = 'collaboration_group_resource'
        unique_together = (('module_code', 'resource_type', 'resource_id'),)
        indexes = (
            ('group_id', 'deleted_at', 'resource_created_at'),
            ('group_id', 'module_code'),
        )
