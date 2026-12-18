"""collaboration 发布的消费侧标准模型（对应消费模块 `application/common/dto.py` 放置位置）。

不是 collaboration 的 wire 协议；消费方 adapter 用
`ContractModel.model_validate(resp.model_dump())` 把提供方响应映射到本模型。
"""
from pydantic import BaseModel, Field

from app.contracts.collaboration.application.common.enums import (
    GroupRoleEnum,
    GroupStatusEnum,
)
from app.contracts.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import UserId


class GroupRef(BaseModel):
    """组展示引用；含已删组，`deleted` 供消费方判断是否还能作为归属 / 共享目标。"""
    id: GroupId
    name: str
    status: GroupStatusEnum
    deleted: bool


class GroupRoleEntry(BaseModel):
    """用户在单个组内的有效角色（展示值）。"""
    group_id: GroupId
    role: GroupRoleEnum


class GroupScope(BaseModel):
    """用户在 collaboration 授权模型中的范围（请求级解析结果）。"""
    user_id: UserId
    direct_group_ids: frozenset[GroupId] = frozenset()
    effective_group_ids: frozenset[GroupId] = frozenset()
    governance_group_ids: frozenset[GroupId] = frozenset()
    participant_group_ids: frozenset[GroupId] = frozenset()
    roles: list[GroupRoleEntry] = Field(default_factory=list)
