from abc import abstractmethod
from uuid import UUID

from pydantic import BaseModel

from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupSortFieldEnum
from app.collaboration.domain.shared.enums import (
    GroupOwnerKindEnum,
    GroupStatusEnum,
    SortOrderEnum,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import UserId
from app.core.domain.repositories import BaseRepository
from app.core.utils.schemas import PageResult


class SearchGroup(BaseModel):
    """group 检索条件（分页列表用）。

    `deleted=True` = 只看回收站；缺省只看未删。`status` 只筛业务状态。
    `group_ids=None` = 不限（管理侧）；`frozenset()` = 无结果（用户没有任何组）。
    """
    keyword: str | None = None                                # name / description 模糊
    status: GroupStatusEnum | None = None
    searchable: bool | None = None                             # 只筛「可被发现」策略
    owner_kind: GroupOwnerKindEnum | None = None
    owner_id: UUID | None = None
    group_ids: frozenset[GroupId] | None = None                # 可见范围（用户侧）
    deleted: bool = False
    sort_by: GroupSortFieldEnum = GroupSortFieldEnum.CREATED_AT
    order: SortOrderEnum = SortOrderEnum.DESC


class GroupRepository(BaseRepository[GroupId, Group]):
    """group 聚合仓储。

    成员、参与关系是独立聚合，不在此仓储内装配。
    """

    @abstractmethod
    async def get_by_ids(self, group_ids: list[GroupId], *,
                         include_deleted: bool = False) -> list[Group]: ...

    @abstractmethod
    async def search(self, search_by: SearchGroup, page_size: int, page: int) -> PageResult[Group]:
        """分页检索（管理 / 发现列表共用）。"""
        ...

    @abstractmethod
    async def get_owned_by_groups(self, group_ids: list[GroupId], *,
                                  include_deleted: bool = False) -> list[Group]:
        """owner 是这些 group 的组（解散前检查用）。"""
        ...

    @abstractmethod
    async def get_owned_by_user(self, user_id: UserId, *,
                                include_deleted: bool = False) -> list[Group]:
        """owner 是该用户的组（用户彻底删除后的 owner 转移用）。"""
        ...
