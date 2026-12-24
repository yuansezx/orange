from abc import abstractmethod
from uuid import UUID

from app.collaboration.domain.group_resource.entities import GroupResource
from app.collaboration.domain.shared.value_objects import GroupId, GroupResourceId
from app.core.domain.repositories import BaseRepository
from app.core.utils.schemas import PageResult


class GroupResourceRepository(BaseRepository[GroupResourceId, GroupResource]):
    """组资源索引仓储。

    `(module_code, resource_type, resource_id)` 唯一；模块按该身份 upsert / 软删。
    """

    @abstractmethod
    async def get_by_ref(self, module_code: str, resource_type: str,
                         resource_id: UUID, *,
                         include_deleted: bool = False) -> GroupResource | None: ...

    @abstractmethod
    async def get_by_group_id(self, group_id: GroupId, *,
                              include_deleted: bool = False) -> list[GroupResource]:
        """组内全部资源索引（彻底删除级联用；含已软删行）。"""
        ...

    @abstractmethod
    async def search_by_group(self, group_id: GroupId, *, page: int, page_size: int,
                              module_code: str | None = None) -> PageResult[GroupResource]:
        """组内资源分页列表；默认只返回未删，按资源创建时间倒序。"""
        ...

    @abstractmethod
    async def count_by_module(self, group_id: GroupId) -> dict[str, int]:
        """按模块统计组内未删资源数量（展示用，不参与授权）。"""
        ...
