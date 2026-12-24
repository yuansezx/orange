from abc import abstractmethod
from datetime import datetime

from app.core.domain.repositories import BaseRepository
from app.iam.domain.api_key.entities import ApiKey
from app.iam.domain.api_key.enums import ApiKeyStateEnum
from app.iam.domain.shared.value_objects import ApiKeyId, UserId


class ApiKeyRepository(BaseRepository[ApiKeyId, ApiKey]):
    """API Key 仓储接口。

    key 是用户凭据（PAT），生命周期独立于用户；权限/数据范围不落派生值，
    认证时由用户快照与 key 的选择项合成。

    **失效与删除正交**：吊销写 `revoked_at`（凭据失效但记录保留）；删除是软删
    （写 `deleted_at`，管理侧回收站可见、可恢复），物理删行由管理侧单独执行。
    """

    @abstractmethod
    async def get_by_ids(self, entity_ids: list[ApiKeyId], *,
                         include_deleted: bool = False) -> list[ApiKey]:
        """按 id 批量取（批量操作 / 回收站恢复 / 彻底删除用）。"""
        ...

    @abstractmethod
    async def get_by_token_hash(self, token_hash: str, *,
                                include_deleted: bool = False) -> ApiKey | None:
        """按整串 token 的摘要查（认证路径）；默认不返回已吊销的 key。

        返回完整实体（含有效的 `last_used_at`）。
        """
        ...

    @abstractmethod
    async def get_all(self, user_id: UserId | None = None,
                      state: ApiKeyStateEnum | None = None,
                      deleted: bool = False,
                      deleted_after: datetime | None = None) -> list[ApiKey]:
        """`user_id=None` 取全部用户（管理端）；`state` 按派生状态过滤；
        `deleted=False` 只看未删、`True` 只看回收站。

        `deleted_after` 只对回收站生效（用户侧保留期展示），下推到 SQL；
        管理侧不传，看全部已删。用户自助列表传 `user_id`，数量通常很少，不分页。
        """
        ...

    @abstractmethod
    async def update_last_used(self, api_key_id: ApiKeyId, used_at: datetime) -> None:
        """只更新最近使用时间；不盖 updated_at / updated_by。认证装载时调用。"""
        ...

    @abstractmethod
    async def hard_delete_by_user(self, user_id: UserId) -> int:
        """物理清理：用户彻底删除时移除其全部 key（应用层级联，避免悬空凭据）。"""
        ...
