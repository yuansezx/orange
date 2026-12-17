from datetime import datetime
from typing import ClassVar
from uuid import UUID

from pydantic import Field

from app.collaboration.domain.shared.enums import GroupVisibilityEnum
from app.contracts.iam import UserId
from app.core.domain.events import BaseEvent, EventDeliveryEnum
from app.core.domain.value_objects import EventId


class GroupResourceChanged(BaseEvent):
    """资源登记 / 转移 / 可见性变更的事实。

    visibility 暂不在薄索引里，事件携带；`revision` 是写后索引行的
    `updated_at / created_at`，订阅者用它与当前行比较，防止旧可见性回退。
    `previous_*` 是旧事实，供引擎清理旧边。
    """
    delivery: ClassVar[EventDeliveryEnum] = EventDeliveryEnum.AT_LEAST_ONCE
    id: EventId = Field(default_factory=EventId.new)
    module_code: str
    resource_type: str
    resource_id: UUID
    revision: datetime
    visibility: GroupVisibilityEnum
    previous_group_id: UUID | None = None
    previous_created_by: UserId | None = None


class GroupResourceRemoved(BaseEvent):
    """资源被软删 / 从组索引移除的事实。"""
    delivery: ClassVar[EventDeliveryEnum] = EventDeliveryEnum.AT_LEAST_ONCE
    id: EventId = Field(default_factory=EventId.new)
    module_code: str
    resource_type: str
    resource_id: UUID
