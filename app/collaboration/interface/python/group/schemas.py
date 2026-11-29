"""组公开 Python API 的契约 schema。"""
from uuid import UUID

from pydantic import BaseModel, Field

from app.collaboration.domain.shared.enums import GroupRoleEnum, GroupStatusEnum


class GroupRefResp(BaseModel):
    """组展示引用；含已删组，`deleted` 供消费方判断是否还能作为归属 / 共享目标。"""
    id: UUID
    name: str
    status: GroupStatusEnum
    deleted: bool


class GroupRoleItemResp(BaseModel):
    group_id: UUID
    role: GroupRoleEnum


class GroupScopeResp(BaseModel):
    """用户在 collaboration 授权模型中的范围（请求级解析结果）。"""
    user_id: UUID
    direct_group_ids: frozenset[UUID] = frozenset()
    effective_group_ids: frozenset[UUID] = frozenset()
    governance_group_ids: frozenset[UUID] = frozenset()
    participant_group_ids: frozenset[UUID] = frozenset()
    roles: list[GroupRoleItemResp] = Field(default_factory=list)


class GroupRoleResp(BaseModel):
    group_id: UUID
    role: GroupRoleEnum | None = None
