"""用户偏好用例的应用层 DTO。"""
from datetime import datetime

from pydantic import BaseModel, JsonValue

from app.iam.domain.preference.entities import UserPreference


class SetPreferenceIn(BaseModel):
    """设置单条偏好（upsert，last-write-wins）。"""
    client: str
    namespace: str
    key: str
    value: JsonValue


class GetPreferencesIn(BaseModel):
    """我的偏好查询参数：按 client / namespace 过滤（省略 = 全部）。"""
    client: str | None = None
    namespace: str | None = None


class DeletePreferencesIn(BaseModel):
    """清除偏好参数：按 client / namespace / key 过滤；全部省略 = 清空我的全部偏好。"""
    client: str | None = None
    namespace: str | None = None
    key: str | None = None


class PreferenceOut(BaseModel):
    client: str
    namespace: str
    key: str
    value: JsonValue
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, preference: UserPreference) -> 'PreferenceOut':
        return cls(
            client=preference.client,
            namespace=preference.namespace,
            key=preference.key,
            value=preference.value,
            created_at=preference.created_at,
            updated_at=preference.updated_at,
        )
