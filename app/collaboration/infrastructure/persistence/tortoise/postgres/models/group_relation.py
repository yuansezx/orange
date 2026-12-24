from future_uuid import uuid7
from tortoise import fields

from app.collaboration.domain.shared.enums import GroupRelationRoleEnum
from app.core.infrastructure.persistence.tortoise.models import AuditableModel


class GroupRelationModel(AuditableModel):
    """组参与关系表（source → target；一行 / (source, target)）。"""

    id = fields.UUIDField(primary_key=True, default=uuid7)
    source_group_id = fields.UUIDField()
    target_group_id = fields.UUIDField()
    role = fields.CharEnumField(GroupRelationRoleEnum, max_length=32)

    class Meta:
        table = 'collaboration_group_relation'
        unique_together = (('source_group_id', 'target_group_id'),)
        # source 前缀已被唯一索引覆盖；target 单列索引供入边 / 反向闭包
        indexes = (('target_group_id',),)
