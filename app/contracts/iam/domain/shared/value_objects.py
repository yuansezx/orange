"""iam 身份/权限契约用到的值对象（原样抽自 `iam/domain/shared/value_objects.py`）。

只搬快照相关的部分；只用于 iam 内部聚合的值对象（`PermissionId` / `ResourceId` 等）不在此。
"""
from typing import Self

from pydantic import BaseModel, ConfigDict

from app.contracts.iam.domain.shared.enums import DataScopeEnum
from app.core.domain.value_objects import BaseEntityId


class UserId(BaseEntityId):
    pass


class RoleId(BaseEntityId):
    pass


class DeptId(BaseEntityId):
    pass


class ApiKeyId(BaseEntityId):
    pass


class RoleSummary(BaseModel):
    """角色的精简视图（供 CurrentUser 缓存展示 / 可选角色码检查；非完整聚合）。"""
    model_config = ConfigDict(frozen=True)

    id: RoleId
    code: str
    name: str


class DeptSummary(BaseModel):
    """部门快照（当前用户所属部门）；`ancestors` 为根 → 父，不含自己。"""
    model_config = ConfigDict(frozen=True)

    id: DeptId
    name: str
    ancestors: tuple[DeptId, ...] = ()


class DataScopeSpec(BaseModel):
    """数据范围**规约**（selection）——解析结果，供仓储/查询**翻译**成过滤条件（不推导政策）。"""
    model_config = ConfigDict(frozen=True)

    kind: DataScopeEnum
    dept_ids: frozenset[DeptId] = frozenset()   # CUSTOM 的指定部门（DEPT_AND_CHILD 展开后和DEPT的dept_id也放这）
    actor_id: UserId | None = None              # SELF：本人 id

    @classmethod
    def all(cls) -> Self:
        return cls(kind=DataScopeEnum.ALL)

    @classmethod
    def own(cls, actor_id: UserId) -> Self:
        return cls(kind=DataScopeEnum.SELF, actor_id=actor_id)

    @classmethod
    def custom(cls, dept_ids) -> Self:
        return cls(kind=DataScopeEnum.CUSTOM, dept_ids=frozenset(dept_ids))
