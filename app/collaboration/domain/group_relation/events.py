from typing import ClassVar
from uuid import UUID

from pydantic import Field

from app.core.domain.events import BaseEvent, EventDeliveryEnum
from app.core.domain.value_objects import EventId


class GroupRelationChanged(BaseEvent):
    """组参与关系被添加 / 改上限 / 移除（软删）的事实。

    at-least-once：订阅者按当前关系行收敛，重试 / 乱序安全。
    """
    delivery: ClassVar[EventDeliveryEnum] = EventDeliveryEnum.AT_LEAST_ONCE
    id: EventId = Field(default_factory=EventId.new)
    source_group_id: UUID
    target_group_id: UUID
