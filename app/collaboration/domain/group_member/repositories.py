from abc import abstractmethod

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
