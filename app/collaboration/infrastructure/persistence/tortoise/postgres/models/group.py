from future_uuid import uuid7
from tortoise import fields

from app.collaboration.domain.shared.enums import (
    GroupJoinModeEnum,
    GroupOwnerKindEnum,
    GroupStatusEnum,
)
from app.core.infrastructure.persistence.tortoise.models import AuditableModel


class GroupModel(AuditableModel):
    """组聚合的表模型（与领域实体 app.collaboration.domain.group.entities.Group 分离）。"""

    id = fields.UUIDField(primary_key=True, default=uuid7)
    name = fields.CharField(max_length=64)
    description = fields.TextField(null=True)
    owner_kind = fields.CharEnumField(GroupOwnerKindEnum, max_length=32)
    owner_id = fields.UUIDField()
    status = fields.CharEnumField(GroupStatusEnum, max_length=32)
    searchable = fields.BooleanField(default=False)
    join_mode = fields.CharEnumField(
        GroupJoinModeEnum, max_length=16, default=GroupJoinModeEnum.DISABLED)

    class Meta:
        table = 'collaboration_group'
        indexes = (
            ('owner_kind', 'owner_id'),
            ('status',),
        )
