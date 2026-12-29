from abc import abstractmethod

from app.core.domain.repositories import BaseRepository
from app.iam.domain.preference.entities import UserPreference
from app.iam.domain.shared.value_objects import PreferenceId, UserId


class UserPreferenceRepository(BaseRepository[PreferenceId, UserPreference]):
    """用户偏好仓储接口。

    偏好没有软删：reset / 用户硬删清理都是物理删行；`get` 的 `include_deleted`
    仅为满足 `BaseRepository` 契约，忽略即可。
    """

    @abstractmethod
    async def get_by_key(self, user_id: UserId, client: str,
                         namespace: str, key: str) -> UserPreference | None:
        """按唯一键取一条。"""
        ...

    @abstractmethod
    async def get_all(self, user_id: UserId, *, client: str | None = None,
                      namespace: str | None = None) -> list[UserPreference]:
        """取某用户的偏好（可选按 client / namespace 过滤），按 client / namespace / key 排序。"""
        ...

    @abstractmethod
    async def count_by_user(self, user_id: UserId) -> int:
        """某用户当前偏好条目数（容量淘汰校验用）。"""
        ...

    @abstractmethod
    async def delete_oldest_by_user(self, user_id: UserId, limit: int) -> int:
        """按 `updated_at` 从旧到新删除最多 `limit` 条（容量满时淘汰）；返回删除行数。"""
        ...

    @abstractmethod
    async def delete_by_key(self, user_id: UserId, client: str,
                            namespace: str, key: str) -> int:
        """按唯一键物理删除（reset 单条）；返回删除行数。"""
        ...

    @abstractmethod
    async def delete_all(self, user_id: UserId, *, client: str | None = None,
                         namespace: str | None = None, key: str | None = None) -> int:
        """按可选过滤条件物理删除（reset）；条件全空 = 清空该用户全部偏好。"""
        ...

    @abstractmethod
    async def hard_delete_by_user(self, user_id: UserId) -> int:
        """物理清理：用户彻底删除时移除其全部偏好（应用层同事务调用）。"""
        ...
