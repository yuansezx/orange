from abc import abstractmethod
from uuid import UUID

from app.core.domain.repositories import BaseRepository
from app.collaboration.domain.group_resource_share.entities import GroupResourceShare
from app.collaboration.domain.group_resource_share.enums import (
    ResourceShareTargetKindEnum,
)
from app.collaboration.domain.shared.value_objects import GroupResourceShareId


class GroupResourceShareRepository(
        BaseRepository[GroupResourceShareId, GroupResourceShare]):
    """资源共享仓储；`(module_code, resource_type, resource_id,
    target_kind, target_id)` 唯一。"""

    @abstractmethod
    async def get_by_target(
            self, module_code: str, resource_type: str, resource_id: UUID,
            target_kind: ResourceShareTargetKindEnum, target_id: UUID, *,
            include_deleted: bool = False) -> GroupResourceShare | None: ...

    @abstractmethod
    async def get_by_resource(
            self, module_code: str, resource_type: str, resource_id: UUID, *,
            include_deleted: bool = False) -> list[GroupResourceShare]:
        """某资源的共享列表；默认只返回未撤销。"""
        ...
