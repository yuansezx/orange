from abc import abstractmethod
from uuid import UUID

from app.core.domain.repositories import BaseRepository
from app.collaboration.domain.group_member.entities import GroupMember
from app.collaboration.domain.shared.value_objects import GroupId, GroupMemberId


class GroupMemberRepository(BaseRepository[GroupMemberId, GroupMember]):
    """group 直接成员仓储。

    唯一性由 DB `(group_id, user_id)` 兜底；移除是软删，重新添加走复活同一行。
    """

    @abstractmethod
    async def get_by_group_and_user(self, group_id: GroupId, user_id: UUID, *,
                                    include_deleted: bool = False) -> GroupMember | None: ...

    @abstractmethod
    async def get_by_group_id(self, group_id: GroupId, *,
                              include_deleted: bool = False) -> list[GroupMember]: ...

    @abstractmethod
    async def get_by_group_ids(self, group_ids: list[GroupId], *,
                               include_deleted: bool = False) -> list[GroupMember]:
        """批量取多组成员（participants 闭包 / 派生角色解析用）。"""
        ...

    @abstractmethod
    async def get_by_user_id(self, user_id: UUID, *,
                             include_deleted: bool = False) -> list[GroupMember]:
        """用户的直接成员行（构建 GroupScope 用）。"""
        ...

    @abstractmethod
    async def get_by_group_and_users(self, group_id: GroupId, user_ids: list[UUID], *,
                                     include_deleted: bool = False) -> list[GroupMember]:
        """按组 + 指定用户取成员行（增量增删 / 复活用）。"""
        ...

    @abstractmethod
    async def hard_delete_by_group(self, group_id: GroupId) -> int:
        """物理清理从属行（彻底删除组时用）。"""
        ...

    @abstractmethod
    async def hard_delete_by_user(self, user_id: UUID) -> int:
        """物理清理悬空引用：删掉该用户的全部成员行（彻底删除用户时用）。"""
        ...
