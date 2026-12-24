from abc import abstractmethod
from uuid import UUID

from app.collaboration.domain.group_resource_share.entities import GroupResourceShare
from app.collaboration.domain.group_resource_share.enums import (
    ResourceShareTargetKindEnum,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupResourceShareId,
)
from app.contracts.iam import UserId
from app.core.domain.repositories import BaseRepository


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

    @abstractmethod
    async def get_by_target_group(
            self, group_id: GroupId, *,
            include_deleted: bool = False) -> list[GroupResourceShare]:
        """共享给某组的全部行（彻底删除级联用；含已撤销）。"""
        ...

    @abstractmethod
    async def get_by_target_user(
            self, user_id: UserId, *,
            include_deleted: bool = False) -> list[GroupResourceShare]:
        """共享给某用户的全部行（用户彻底删除后的清理用）。"""
        ...
