"""组资源索引 / 共享 / 转移公开 Python API 的契约 schema。

字段用提供方自己的 VO / 枚举（pydantic 自动完成裸值转换）；wire 仍是裸值。
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.collaboration.application.group_resource_transfer.enums import (
    GroupResourceTransferActionEnum,
    GroupResourceTransferViewEnum,
)
from app.collaboration.domain.group_resource_share.enums import (
    ResourceShareTargetKindEnum,
)
from app.collaboration.domain.group_resource_transfer.enums import (
    GroupResourceTransferStatusEnum,
)
from app.collaboration.domain.shared.enums import GroupVisibilityEnum
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupResourceShareId,
    GroupResourceTransferId,
)
from app.contracts.iam import ApiKeyId, AuthMethodEnum, UserId
from app.core.application.dto import RequestMeta


class OperatorReq(BaseModel):
    """模块侧操作人上下文（模块从自己的认证结果映射；wire 传裸值）。"""
    user_id: UserId
    auth_method: AuthMethodEnum | None = None
    api_key_id: ApiKeyId | None = None


class UpsertGroupResourceReq(BaseModel):
    """资源创建 / 转移 / 恢复 / visibility 变更后同步索引与引擎关系；按 `(module_code, resource_type, resource_id)` 幂等。"""
    group_id: GroupId
    module_code: str
    resource_type: str
    resource_id: UUID
    created_by: UserId
    resource_created_at: datetime
    visibility: GroupVisibilityEnum = GroupVisibilityEnum.SELF


class RemoveGroupResourceReq(BaseModel):
    """资源软删后同步索引；幂等。"""
    module_code: str
    resource_type: str
    resource_id: UUID
    operator_id: UserId | None = None


# ---------------- 共享 ----------------

class ShareResourceReq(BaseModel):
    """共享资源给用户 / 组（本体可见、只读、不传递）。"""
    module_code: str
    resource_type: str
    resource_id: UUID
    target_kind: ResourceShareTargetKindEnum
    target_id: UUID
    operator: OperatorReq
    # 仅用于审计 target_name（collaboration 不存资源名）；由模块在边界提供
    resource_name: str | None = Field(default=None, max_length=255)
    request_meta: RequestMeta | None = None


class UnshareResourceReq(BaseModel):
    share_id: GroupResourceShareId
    operator: OperatorReq
    resource_name: str | None = Field(default=None, max_length=255)
    request_meta: RequestMeta | None = None


class ListResourceSharesReq(BaseModel):
    module_code: str
    resource_type: str
    resource_id: UUID
    operator: OperatorReq


class ResourceShareResp(BaseModel):
    id: GroupResourceShareId
    module_code: str
    resource_type: str
    resource_id: UUID
    target_kind: ResourceShareTargetKindEnum
    target_id: UUID  # user / group 混合目标，保持裸值
    created_at: datetime
    created_by: UserId


# ---------------- 资源转移请求 ----------------

class InitiateResourceTransferReq(BaseModel):
    module_code: str
    resource_type: str
    resource_id: UUID
    target_group_id: GroupId
    description: str | None = None
    operator: OperatorReq
    request_meta: RequestMeta | None = None


class DecideResourceTransferReq(BaseModel):
    request_id: GroupResourceTransferId
    action: GroupResourceTransferActionEnum
    reason: str | None = None
    operator: OperatorReq
    request_meta: RequestMeta | None = None


class ListResourceTransferRequestsReq(BaseModel):
    module_code: str | None = None
    view: GroupResourceTransferViewEnum = GroupResourceTransferViewEnum.ALL
    operator: OperatorReq


class ResourceTransferResp(BaseModel):
    id: GroupResourceTransferId
    module_code: str
    resource_type: str
    resource_id: UUID
    source_group_id: GroupId
    target_group_id: GroupId
    status: GroupResourceTransferStatusEnum
    description: str | None = None
    invalid_reason: str | None = None
    resolved_at: datetime | None = None
    resolved_by: UserId | None = None
    created_at: datetime
    created_by: UserId
    updated_at: datetime | None = None


class ResourceTransferApprovedResp(BaseModel):
    """转移通过事件转成的公开回调载荷（字段用提供方 VO，wire 仍裸值）。"""
    request_id: GroupResourceTransferId
    module_code: str
    resource_type: str
    resource_id: UUID
    source_group_id: GroupId
    target_group_id: GroupId
    operator_id: UserId
