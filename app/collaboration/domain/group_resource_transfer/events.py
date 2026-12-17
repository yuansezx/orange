from typing import ClassVar
from uuid import UUID

from pydantic import Field

from app.contracts.iam import UserId
from app.core.domain.events import BaseEvent, EventDeliveryEnum
from app.core.domain.value_objects import EventId


class GroupResourceTransferApproved(BaseEvent):
    """资源转移请求已通过的事实。

    at-least-once：资源模块需要据此把自己的行改到目标组，不能丢。
    模块搬完后应回调 `upsert_group_resource`，collaboration 索引与引擎随之收敛。
    跨模块只传裸 UUID / 字符串，事件类型不跨模块（经 listener 转成公开 schema）。
    """
    delivery: ClassVar[EventDeliveryEnum] = EventDeliveryEnum.AT_LEAST_ONCE
    id: EventId = Field(default_factory=EventId.new)
    request_id: UUID
    module_code: str
    resource_type: str
    resource_id: UUID
    source_group_id: UUID
    target_group_id: UUID
    operator_id: UserId
