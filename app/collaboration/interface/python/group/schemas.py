"""组公开 Python API 的契约 schema。

字段用提供方自己的 VO（pydantic 自动完成裸值 ↔ VO）；wire 仍是裸值。
"""
from pydantic import BaseModel, Field

from app.collaboration.domain.shared.enums import GroupRoleEnum, GroupStatusEnum
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import UserId


class GroupRefResp(BaseModel):
    """组展示引用；含已删组，`deleted` 供消费方判断是否还能作为归属 / 共享目标。"""
    id: GroupId
    name: str
    status: GroupStatusEnum
    deleted: bool


class GroupRoleItemResp(BaseModel):
    group_id: GroupId
    role: GroupRoleEnum


class GroupScopeResp(BaseModel):
    """用户在 collaboration 授权模型中的范围（请求级解析结果）。"""
    user_id: UserId
    direct_group_ids: frozenset[GroupId] = frozenset()
    effective_group_ids: frozenset[GroupId] = frozenset()
    governance_group_ids: frozenset[GroupId] = frozenset()
    participant_group_ids: frozenset[GroupId] = frozenset()
    roles: list[GroupRoleItemResp] = Field(default_factory=list)


class GroupRoleResp(BaseModel):
    group_id: GroupId
    role: GroupRoleEnum | None = None
