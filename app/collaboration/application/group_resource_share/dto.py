from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.collaboration.application.common.dto import OperatorIn
from app.collaboration.domain.group_resource_share.entities import GroupResourceShare
from app.collaboration.domain.group_resource_share.enums import (
    ResourceShareTargetKindEnum,
)
from app.collaboration.domain.shared.value_objects import GroupResourceShareId
from app.contracts.iam import UserId
from app.core.application.dto import RequestMeta


class ShareGroupResourceIn(BaseModel):
    """共享资源给用户 / 组（模块经 Python API 调用）。

    `resource_name` 只用于审计 `target_name`（collaboration 不存资源名），可缺省。
    """
    module_code: str
    resource_type: str
    resource_id: UUID
    target_kind: ResourceShareTargetKindEnum
    target_id: UUID
    operator: OperatorIn
    resource_name: str | None = None
    request_meta: RequestMeta | None = None


class UnshareGroupResourceIn(BaseModel):
    share_id: GroupResourceShareId
    operator: OperatorIn
    resource_name: str | None = None
    request_meta: RequestMeta | None = None


class GetGroupResourceSharesIn(BaseModel):
    module_code: str
    resource_type: str
    resource_id: UUID
    operator: OperatorIn


class GroupResourceShareOut(BaseModel):
    id: GroupResourceShareId
    module_code: str
    resource_type: str
    resource_id: UUID
    target_kind: ResourceShareTargetKindEnum
    target_id: UUID
    created_at: datetime
    created_by: UserId

    @classmethod
    def from_domain(cls, share: GroupResourceShare) -> 'GroupResourceShareOut':
        return cls(
            id=share.id,
            module_code=share.module_code,
            resource_type=share.resource_type,
            resource_id=share.resource_id,
            target_kind=share.target_kind,
            target_id=share.target_id,
            created_at=share.created_at,
            created_by=share.created_by,
        )
