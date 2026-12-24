"""collaboration 发布的消费侧标准模型（对应消费模块 `application/common/dto.py` 放置位置）。

不是 collaboration 的 wire 协议；消费方 adapter 用
`ContractModel.model_validate(resp.model_dump())` 把提供方响应映射到本模型。
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.contracts.collaboration.application.common.enums import (
    GroupRoleEnum,
    GroupStatusEnum,
    ResourceShareTargetKindEnum,
)
from app.contracts.collaboration.domain.shared.value_objects import (
    GroupId,
    ResourceShareId,
)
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


class ResourceShare(BaseModel):
    """资源共享记录（本体可见、只读、不传递）；`module_code/resource_type/resource_id` 指向被共享的资源。"""
    id: ResourceShareId
    module_code: str
    resource_type: str
    resource_id: UUID
    target_kind: ResourceShareTargetKindEnum
    target_id: UUID  # user / group 混合目标，保持裸值
    created_at: datetime
    created_by: UserId
