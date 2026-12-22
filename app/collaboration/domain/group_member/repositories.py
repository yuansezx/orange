from abc import abstractmethod
from collections.abc import Sequence

from app.collaboration.domain.group_member.entities import GroupMember
from app.collaboration.domain.shared.value_objects import GroupId, GroupMemberId
from app.contracts.iam import UserId
from app.core.domain.repositories import BaseRepository


class GroupMemberRepository(BaseRepository[GroupMemberId, GroupMember]):
    """group 直接成员仓储。

    唯一性由 DB `(group_id, user_id)` 兜底；移除是软删，重新添加走复活同一行。
    """

    @abstractmethod
    async def get_by_group_and_user(self, group_id: GroupId, user_id: UserId, *,
                                    include_deleted: bool = False) -> GroupMember | None: ...

    @abstractmethod
    async def get_by_group_id(self, group_id: GroupId, *,
                              include_deleted: bool = False) -> list[GroupMember]: ...

    @abstractmethod
    async def get_by_user_id(self, user_id: UserId, *,
                             include_deleted: bool = False) -> list[GroupMember]:
        """该用户在所有组的成员行（用户彻底删除后的清理用）。"""
        ...

    @abstractmethod
    async def count_by_group_ids(
            self, group_ids: Sequence[GroupId]) -> dict[GroupId, int]:
        """一批组的直接成员行数（未删；发现列表 member_count 批量装配用）。"""
        ...
