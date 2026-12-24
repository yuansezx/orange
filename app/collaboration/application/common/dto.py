from uuid import UUID

from pydantic import BaseModel, Field

from app.collaboration.domain.shared.enums import (
    GroupOwnerKindEnum,
    GroupRoleEnum,
    GroupStatusEnum,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import ApiKeyId, AuthMethodEnum, UserId


class OperatorIn(BaseModel):
    """跨模块调用时的操作人上下文（裸值入边界后转 VO；模块从自己的认证结果映射）。"""
    user_id: UserId
    auth_method: AuthMethodEnum | None = None
    api_key_id: ApiKeyId | None = None


class UserRefOut(BaseModel):
    """用户展示引用（跨模块 wire 为裸 UUID，模块内用契约 UserId）。"""
    id: UserId
    username: str
    nickname: str
    avatar_url: str | None = None


class GroupRefOut(BaseModel):
    id: GroupId
    name: str


class GroupPublicRefOut(BaseModel):
    """组公开引用（含已删组；供跨模块 Python API 判断归属 / 共享目标）。"""
    id: GroupId
    name: str
    status: GroupStatusEnum
    deleted: bool


class GroupRoleOut(BaseModel):
    group_id: GroupId
    role: GroupRoleEnum


class GroupScopeOut(BaseModel):
    """用户在 collaboration 授权模型中的范围（请求级解析结果）。"""
    user_id: UserId
    direct_group_ids: frozenset[GroupId] = frozenset()
    effective_group_ids: frozenset[GroupId] = frozenset()
    governance_group_ids: frozenset[GroupId] = frozenset()
    participant_group_ids: frozenset[GroupId] = frozenset()
    roles: list[GroupRoleOut] = Field(default_factory=list)


class GroupOwnerOut(BaseModel):
    """组 owner 的展示引用（user 或 group，二选一）。"""
    kind: GroupOwnerKindEnum
    id: UUID
    name: str | None = None
    avatar_url: str | None = None
