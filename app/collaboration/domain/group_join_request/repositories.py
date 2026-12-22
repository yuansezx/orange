from abc import abstractmethod

from app.collaboration.domain.group_join_request.entities import GroupJoinRequest
from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupJoinRequestId,
)
from app.contracts.iam import UserId
from app.core.domain.repositories import BaseRepository


class GroupJoinRequestRepository(
        BaseRepository[GroupJoinRequestId, GroupJoinRequest]):
    """入组申请仓储。

    同一 `(group_id, user_id)` 同时只有一条 pending（`active_key` 唯一索引兜底）；
    终态后可重新申请（新行）。
    """

    @abstractmethod
    async def get_by_group(self, group_id: GroupId, *,
                           status: GroupJoinRequestStatusEnum | None = None,
                           include_deleted: bool = False
                           ) -> list[GroupJoinRequest]: ...

    @abstractmethod
    async def get_by_group_and_user(
            self, group_id: GroupId, user_id: UserId, *,
            status: GroupJoinRequestStatusEnum | None = None,
            include_deleted: bool = False
    ) -> list[GroupJoinRequest]: ...

    @abstractmethod
    async def get_by_user(self, user_id: UserId, *,
                          status: GroupJoinRequestStatusEnum | None = None,
                          include_deleted: bool = False
                          ) -> list[GroupJoinRequest]:
        """该用户在各组提交的申请（「我的申请」/ 用户彻底删除清理用）。"""
        ...

    @abstractmethod
    async def get_by_group_ids_and_user(
            self, group_ids: list[GroupId], user_id: UserId, *,
            status: GroupJoinRequestStatusEnum | None = None
    ) -> list[GroupJoinRequest]:
        """批量查某用户在一批组里的申请（发现列表状态批量装配用）。"""
        ...
