from abc import abstractmethod
from uuid import UUID

from app.core.domain.repositories import BaseRepository
from app.core.utils.schemas import PageResult
from app.collaboration.domain.group_resource.entities import GroupResource
from app.collaboration.domain.shared.value_objects import GroupId, GroupResourceId


class GroupResourceRepository(BaseRepository[GroupResourceId, GroupResource]):
    """组资源索引仓储。

    `(module_code, resource_type, resource_id)` 唯一；模块按该身份 upsert / 软删。
    """

    @abstractmethod
    async def get_by_ref(self, module_code: str, resource_type: str,
                         resource_id: UUID, *,
                         include_deleted: bool = False) -> GroupResource | None: ...

    @abstractmethod
    async def get_by_group(self, group_id: GroupId, *,
                           include_deleted: bool = False) -> list[GroupResource]:
        """某组当前的全部资源引用（解散前判断 / 计数用）。"""
        ...

    @abstractmethod
    async def search_by_group(self, group_id: GroupId, *, page: int, page_size: int,
                              module_code: str | None = None,
                              keyword: str | None = None) -> PageResult[GroupResource]:
        """组内资源分页列表；默认只返回未删，按资源创建时间倒序。"""
        ...

    @abstractmethod
    async def hard_delete_by_group(self, group_id: GroupId) -> int:
        """物理清理某组的全部索引行（彻底删除组时用）。"""
        ...
