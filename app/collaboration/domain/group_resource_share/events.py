from typing import ClassVar
from uuid import UUID

from pydantic import Field

from app.core.domain.events import BaseEvent, EventDeliveryEnum
from app.core.domain.value_objects import EventId


class GroupResourceShareChanged(BaseEvent):
    """资源共享集合变化（共享 / 撤销）的事实。

    at-least-once：投影按当前 DB 共享行重写 `viewer_*` 边，不能丢。
    事件只带资源引用；投影 handler 读全量共享行收敛，乱序/重试安全。
    """
    delivery: ClassVar[EventDeliveryEnum] = EventDeliveryEnum.AT_LEAST_ONCE
    id: EventId = Field(default_factory=EventId.new)
    module_code: str
    resource_type: str
    resource_id: UUID
