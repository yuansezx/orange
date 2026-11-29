from abc import abstractmethod

from app.core.domain.repositories import BaseRepository
from app.collaboration.domain.group_relation.entities import GroupRelation
from app.collaboration.domain.shared.value_objects import GroupId, GroupRelationId


class GroupRelationRepository(BaseRepository[GroupRelationId, GroupRelation]):
    """group 参与关系仓储。

    `(source_group_id, target_group_id)` 唯一；移除是软删，重新添加走复活同一行。
    """

    @abstractmethod
    async def get_by_source_and_target(self, source_group_id: GroupId,
                                       target_group_id: GroupId, *,
                                       include_deleted: bool = False) -> GroupRelation | None: ...

    @abstractmethod
    async def get_by_source(self, source_group_id: GroupId, *,
                            include_deleted: bool = False) -> list[GroupRelation]:
        """该 source 组参与到的 target 组（出边）。"""
        ...

    @abstractmethod
    async def get_by_target(self, target_group_id: GroupId, *,
                            include_deleted: bool = False) -> list[GroupRelation]:
        """参与到该 target 组的 source 组（入边）。"""
        ...

    @abstractmethod
    async def get_by_targets(self, target_group_ids: list[GroupId], *,
                             include_deleted: bool = False) -> list[GroupRelation]:
        """批量取多组入边（participants 反向闭包用）。"""
        ...

    @abstractmethod
    async def get_by_sources(self, source_group_ids: list[GroupId], *,
                             include_deleted: bool = False) -> list[GroupRelation]:
        """批量取多组出边（一跳派生 / participants 闭包用）。"""
        ...

    @abstractmethod
    async def hard_delete_by_group(self, group_id: GroupId) -> int:
        """物理清理从属行（source 或 target 为该组；彻底删除组时用）。"""
        ...
