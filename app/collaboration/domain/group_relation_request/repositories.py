from abc import abstractmethod

from app.core.domain.repositories import BaseRepository
from app.collaboration.domain.group_relation_request.entities import GroupRelationRequest
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupRelationRequestId,
)


class GroupRelationRequestRepository(BaseRepository[GroupRelationRequestId, GroupRelationRequest]):
    """参与关系请求仓储。

    「活跃」= `pending` / `returned`；同一 `(source_group_id, target_group_id)`
    同时只能有一条活跃请求——应用层校验 + DB 部分唯一索引兜底。
    审批用条件更新（status=expected）防并发。
    """

    @abstractmethod
    async def get_active_by_pair(self, source_group_id: GroupId,
                                 target_group_id: GroupId) -> GroupRelationRequest | None:
        """取该组对的活跃请求（pending / returned；并发去重用）。"""
        ...

    @abstractmethod
    async def get_by_source(self, source_group_id: GroupId, *,
                            active_only: bool = False) -> list[GroupRelationRequest]:
        """source 侧的请求列表（`active_only` = pending / returned，供待办查询）。"""
        ...

    @abstractmethod
    async def get_by_target(self, target_group_id: GroupId, *,
                            active_only: bool = False) -> list[GroupRelationRequest]:
        """target 侧的请求列表（`active_only` = pending / returned，供待办查询）。"""
        ...

    @abstractmethod
    async def hard_delete_by_group(self, group_id: GroupId) -> int:
        """物理清理从属行（source 或 target 为该组；彻底删除组时用）。"""
        ...
