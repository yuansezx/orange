from future_uuid import uuid7
from tortoise import Model, fields


class PreferenceValueField(fields.JSONField):
    """偏好值字段：顶层允许任意 JSON（含字符串与 null）。

    Tortoise 原生 `JSONField.to_db_value` 把 `str` 当成已编码的 JSON 文本校验
    （顶层 JSON 字符串如 `'rail'` 会报 invalid json value），这里写库时统一编码
    Python 值；读库沿用父类解码。构造模型时也不要把值作为 kwarg 传入
    （`Model.__init__` 会走 `to_python_value` 误解码），赋值后再保存。
    """

    def to_db_value(self, value, instance):
        self.validate(value)
        return self.encoder(value)


class UserPreferenceModel(Model):
    """用户纯呈现偏好（哑 KV，一行 = 一条显式覆盖值）。"""

    id = fields.UUIDField(primary_key=True, default=uuid7)
    user_id = fields.UUIDField()
    client = fields.CharField(max_length=32)
    namespace = fields.CharField(max_length=64)
    key = fields.CharField(max_length=128)
    value = PreferenceValueField()
    created_at = fields.DatetimeField()
    updated_at = fields.DatetimeField()

    class Meta:
        table = 'iam_user_preference'
        unique_together = (('user_id', 'client', 'namespace', 'key'),)
