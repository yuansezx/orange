from future_uuid import uuid7
from tortoise import fields

from app.core.infrastructure.persistence.tortoise.models import AuditableModel
from app.collaboration.domain.shared.enums import GroupRoleEnum


class GroupMemberModel(AuditableModel):
    """组直接成员表（一行 / (group, user)；移除软删，重加复活同一行）。"""

    id = fields.UUIDField(primary_key=True, default=uuid7)
    group_id = fields.UUIDField()
    user_id = fields.UUIDField()
    role = fields.CharEnumField(GroupRoleEnum, max_length=32)

    class Meta:
        table = 'collaboration_group_member'
        unique_together = (('group_id', 'user_id'),)
        # group_id 前缀已被唯一索引覆盖；user_id 单列索引供 GroupScope 解析
        indexes = (('user_id',),)
