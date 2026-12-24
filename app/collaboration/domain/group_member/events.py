from typing import ClassVar
from uuid import UUID

from pydantic import Field

from app.contracts.iam import UserId
from app.core.domain.events import BaseEvent, EventDeliveryEnum
from app.core.domain.value_objects import EventId


class GroupMemberChanged(BaseEvent):
    """组成员被添加 / 改角色 / 移除（软删）的事实。

    at-least-once：订阅者按当前成员行收敛，重试 / 乱序安全。
    """
    delivery: ClassVar[EventDeliveryEnum] = EventDeliveryEnum.AT_LEAST_ONCE
    id: EventId = Field(default_factory=EventId.new)
    group_id: UUID
    user_id: UserId
