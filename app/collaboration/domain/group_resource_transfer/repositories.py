from abc import abstractmethod
from uuid import UUID

from app.core.domain.repositories import BaseRepository
from app.collaboration.domain.group_resource_transfer.entities import (
    GroupResourceTransfer,
)
from app.collaboration.domain.group_resource_transfer.enums import (
    GroupResourceTransferStatusEnum,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupResourceTransferId,
)


class GroupResourceTransferRepository(
        BaseRepository[GroupResourceTransferId, GroupResourceTransfer]):
    """资源转移请求仓储。

    `group_ids=None` = 不限组（超管）；`[]` = 无结果。
    """

    @abstractmethod
    async def get_by_resource(
            self, module_code: str, resource_type: str, resource_id: UUID, *,
            status: GroupResourceTransferStatusEnum | None = None,
            include_deleted: bool = False) -> list[GroupResourceTransfer]: ...

    @abstractmethod
    async def get_by_source_groups(
            self, group_ids: list[GroupId] | None, *,
            module_code: str | None = None,
            status: GroupResourceTransferStatusEnum | None = None,
            include_deleted: bool = False,
    ) -> list[GroupResourceTransfer]: ...

    @abstractmethod
    async def get_by_target_groups(
            self, group_ids: list[GroupId] | None, *,
            module_code: str | None = None,
            status: GroupResourceTransferStatusEnum | None = None,
            include_deleted: bool = False,
    ) -> list[GroupResourceTransfer]: ...
