from abc import abstractmethod

from app.core.domain.repositories import BaseRepository
from app.collaboration.domain.group_relation_request.entities import GroupRelationRequest
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupRelationRequestId,
)


class GroupRelationRequestRepository(BaseRepository[GroupRelationRequestId, GroupRelationRequest]):
    """参与关系请求仓储。

    「活跃」= `pending` / `returned`；**同一组对允许多个活跃请求**。
    一个请求通过后，应用层把同组对其他活跃请求置为 `invalidated`。
    """

    @abstractmethod
    async def get_by_pair(self, source_group_id: GroupId,
                          target_group_id: GroupId, *,
                          active_only: bool = False,
                          include_deleted: bool = False
                          ) -> list[GroupRelationRequest]:
        """按有序组对取请求（审批通过后批量失效同组对其他活跃请求用）。"""
        ...

    @abstractmethod
    async def get_by_source(self, source_group_id: GroupId, *,
                            active_only: bool = False,
                            include_deleted: bool = False
                            ) -> list[GroupRelationRequest]:
        """source 侧的请求列表（`active_only` = pending / returned，供待办查询）。"""
        ...

    @abstractmethod
    async def get_by_target(self, target_group_id: GroupId, *,
                            active_only: bool = False,
                            include_deleted: bool = False
                            ) -> list[GroupRelationRequest]:
        """target 侧的请求列表（`active_only` = pending / returned，供待办查询）。"""
        ...
