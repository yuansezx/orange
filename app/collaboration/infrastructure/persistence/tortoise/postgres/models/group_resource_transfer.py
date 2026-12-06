from future_uuid import uuid7
from tortoise import fields

from app.core.infrastructure.persistence.tortoise.models import AuditableModel
from app.collaboration.domain.group_resource_transfer.enums import (
    GroupResourceTransferStatusEnum,
)


class GroupResourceTransferModel(AuditableModel):
    """资源转移请求表。

    `active_key` 在 pending 时等于资源引用键、终态为 NULL；唯一约束保证
    「一个资源同时只有一条活跃转移请求」（Postgres UNIQUE 允许多个 NULL）。
    """

    id = fields.UUIDField(primary_key=True, default=uuid7)
    module_code = fields.CharField(max_length=64)
    resource_type = fields.CharField(max_length=64)
    resource_id = fields.UUIDField()
    source_group_id = fields.UUIDField()
    target_group_id = fields.UUIDField()
    description = fields.TextField(null=True)
    status = fields.CharEnumField(
        GroupResourceTransferStatusEnum, max_length=20)
    active_key = fields.CharField(max_length=255, null=True, unique=True)
    invalid_reason = fields.CharField(max_length=512, null=True)
    resolved_at = fields.DatetimeField(null=True)
    resolved_by = fields.UUIDField(null=True)

    class Meta:
        table = 'collaboration_group_resource_transfer'
        indexes = (
            ('source_group_id', 'status'),
            ('target_group_id', 'status'),
            ('module_code', 'resource_type', 'resource_id'),
        )
