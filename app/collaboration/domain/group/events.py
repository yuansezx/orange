from typing import ClassVar
from uuid import UUID

from pydantic import Field

from app.core.domain.events import BaseEvent, EventDeliveryEnum
from app.core.domain.value_objects import EventId


class GroupOwnerChanged(BaseEvent):
    """组的 owner principal 已变更（建组 / 转让）。

    at-least-once：引擎投影必须收敛到当前 owner，不能丢。
    """
    delivery: ClassVar[EventDeliveryEnum] = EventDeliveryEnum.AT_LEAST_ONCE
    id: EventId = Field(default_factory=EventId.new)
    group_id: UUID


class GroupDissolved(BaseEvent):
    """组被解散（软删）的事实。

    at-least-once：模块需要级联软删属于该组的资源，不能丢。
    跨模块只传裸 UUID（group_id / operator_id），事件类型与值对象不跨模块。
    """
    delivery: ClassVar[EventDeliveryEnum] = EventDeliveryEnum.AT_LEAST_ONCE
    id: EventId = Field(default_factory=EventId.new)
    group_id: UUID
    operator_id: UUID


class GroupRestored(BaseEvent):
    """组从回收站恢复的事实。

    at-least-once：引擎投影需要按当前 DB 事实重建 owner / 成员 / 参与关系；
    模块可据此决定是否复活自己的资源（只复活随组删的那批由模块判定）。
    跨模块只传裸 UUID（group_id / operator_id），事件类型与值对象不跨模块。
    """
    delivery: ClassVar[EventDeliveryEnum] = EventDeliveryEnum.AT_LEAST_ONCE
    id: EventId = Field(default_factory=EventId.new)
    group_id: UUID
    operator_id: UUID


class GroupHardDeleted(BaseEvent):
    """组被彻底删除的事实（物理删除，仅管理侧）。

    at-least-once：引擎投影需要清理该组遗留的全部关系；DB 行已不存在，
    投影只做幂等的 `delete_group`。模块资源不随组硬删，当前只供自身投影消费。
    """
    delivery: ClassVar[EventDeliveryEnum] = EventDeliveryEnum.AT_LEAST_ONCE
    id: EventId = Field(default_factory=EventId.new)
    group_id: UUID
    operator_id: UUID
