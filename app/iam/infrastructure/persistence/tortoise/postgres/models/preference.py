from future_uuid import uuid7
from tortoise import Model, fields


class UserPreferenceModel(Model):
    """用户纯呈现偏好（哑 KV，一行 = 一条显式覆盖值）。"""

    id = fields.UUIDField(primary_key=True, default=uuid7)
    user_id = fields.UUIDField()
    client = fields.CharField(max_length=32)
    namespace = fields.CharField(max_length=64)
    key = fields.CharField(max_length=128)
    value = fields.JSONField()
    created_at = fields.DatetimeField()
    updated_at = fields.DatetimeField()

    class Meta:
        table = 'iam_user_preference'
        unique_together = (('user_id', 'client', 'namespace', 'key'),)
