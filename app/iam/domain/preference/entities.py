from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, field_validator

from app.iam.domain.preference.exceptions import (
    InvalidPreferenceKeyException,
    InvalidPreferenceValueException,
)
from app.iam.domain.shared.value_objects import PreferenceId, UserId

PREFERENCE_CLIENT_MAX_LENGTH = 32
PREFERENCE_NAMESPACE_MAX_LENGTH = 64
PREFERENCE_KEY_MAX_LENGTH = 128
# 单值上限：按 JSON 紧凑序列化后的 UTF-8 字节数计
PREFERENCE_VALUE_MAX_BYTES = 4096
# 每用户保留容量（含所有 client / namespace）：不是拒绝线，新增超限时淘汰最久未更新的条目
PREFERENCE_MAX_PER_USER = 500

# 标识组件不允许空白或控制字符；语义（词表 / 命名规则）由前端约定，后端不枚举
_FORBIDDEN_CHAR_PATTERN = re.compile(r'[\s\x00-\x1f\x7f]')


class UserPreference(BaseModel):
    """用户纯呈现偏好的一条显式覆盖值（哑 KV，值对后端不透明）。

    - 唯一键 `(user_id, client, namespace, key)`；`client` 预留多端分区，后端不枚举。
    - 只存用户显式改过的覆盖值；未设置不写库，reset 物理删行回默认。
    - 写入语义为 last-write-wins（无 revision）。
    """

    id: PreferenceId
    user_id: UserId
    client: str
    namespace: str
    key: str
    value: Any
    created_at: datetime
    updated_at: datetime

    @staticmethod
    def _normalize_token(value: str, *, label: str, max_length: int) -> str:
        if not isinstance(value, str):
            raise InvalidPreferenceKeyException(f'{label}必须是字符串')
        normalized = value.strip()
        if not normalized or len(normalized) > max_length:
            raise InvalidPreferenceKeyException(
                f'{label}长度必须在 1-{max_length} 之间')
        if _FORBIDDEN_CHAR_PATTERN.search(normalized):
            raise InvalidPreferenceKeyException(f'{label}不能包含空白或控制字符')
        return normalized

    @staticmethod
    def normalize_client(value: str) -> str:
        return UserPreference._normalize_token(
            value, label='client', max_length=PREFERENCE_CLIENT_MAX_LENGTH)

    @staticmethod
    def normalize_namespace(value: str) -> str:
        return UserPreference._normalize_token(
            value, label='namespace', max_length=PREFERENCE_NAMESPACE_MAX_LENGTH)

    @staticmethod
    def normalize_key(value: str) -> str:
        return UserPreference._normalize_token(
            value, label='key', max_length=PREFERENCE_KEY_MAX_LENGTH)

    @staticmethod
    def normalize_value(value: Any) -> Any:
        """校验 JSON 合法性 / 单值大小，并归一成纯 JSON 结构（tuple / 数字类型等）。"""
        try:
            serialized = json.dumps(
                value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise InvalidPreferenceValueException('偏好值必须是合法 JSON') from exc
        if len(serialized.encode('utf-8')) > PREFERENCE_VALUE_MAX_BYTES:
            raise InvalidPreferenceValueException(
                f'偏好值不能超过 {PREFERENCE_VALUE_MAX_BYTES} 字节（UTF-8）')
        return json.loads(serialized)

    @field_validator('client')
    @classmethod
    def _validate_client(cls, value: str) -> str:
        return cls.normalize_client(value)

    @field_validator('namespace')
    @classmethod
    def _validate_namespace(cls, value: str) -> str:
        return cls.normalize_namespace(value)

    @field_validator('key')
    @classmethod
    def _validate_key(cls, value: str) -> str:
        return cls.normalize_key(value)

    @field_validator('value', mode='before')
    @classmethod
    def _validate_value(cls, value: Any) -> Any:
        return cls.normalize_value(value)

    def change_value(self, value: Any, now: datetime | None = None) -> None:
        """覆盖值（LWW）：只更新 value 与 updated_at。"""
        self.value = self.normalize_value(value)
        self.updated_at = now or datetime.now(UTC)
