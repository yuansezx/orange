"""组资源索引公开 Python API 的契约 schema（跨模块只传裸 UUID / 字符串）。"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.collaboration.domain.shared.enums import GroupVisibilityEnum


class UpsertGroupResourceReq(BaseModel):
    """资源创建 / 转移 / 恢复 / visibility 变更后同步索引与引擎关系；按 `(module_code, resource_type, resource_id)` 幂等。"""
    group_id: UUID
    module_code: str
    resource_type: str
    resource_id: UUID
    created_by: UUID
    resource_created_at: datetime
    visibility: GroupVisibilityEnum = GroupVisibilityEnum.SELF


class RemoveGroupResourceReq(BaseModel):
    """资源软删后同步索引；幂等。"""
    module_code: str
    resource_type: str
    resource_id: UUID
    operator_id: UUID | None = None
