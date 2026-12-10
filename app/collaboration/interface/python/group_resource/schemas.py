"""组资源索引 / 共享 / 转移公开 Python API 的契约 schema。

跨模块只传裸 UUID / 字符串；枚举按稳定字符串契约。
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.collaboration.application.common.enums import AuthMethodEnum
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
from app.core.application.dto import RequestMeta


class OperatorReq(BaseModel):
    """模块侧操作人上下文（模块从自己的认证结果映射为裸值）。"""
    user_id: UUID
    is_super_admin: bool = False
    auth_method: AuthMethodEnum | None = None
    api_key_id: UUID | None = None


class UpsertGroupResourceReq(BaseModel):
    """资源创建 / 转移 / 恢复 / visibility 变更后同步索引与引擎关系；按 `(module_code, resource_type, resource_id)` 幂等。"""
    group_id: UUID
    module_code: str
    resource_type: str
    resource_id: UUID
    created_by: UUID
    resource_created_at: datetime
    visibility: GroupVisibilityEnum = GroupVisibilityEnum.SELF


class RemoveGroupResourceReq(BaseModel):
    """资源软删后同步索引；幂等。"""
    module_code: str
    resource_type: str
    resource_id: UUID
    operator_id: UUID | None = None


# ---------------- 共享 ----------------

class ShareResourceReq(BaseModel):
    """共享资源给用户 / 组（本体可见、只读、不传递）。"""
    module_code: str
    resource_type: str
    resource_id: UUID
    target_kind: ResourceShareTargetKindEnum
    target_id: UUID
    operator: OperatorReq
    request_meta: RequestMeta | None = None


class UnshareResourceReq(BaseModel):
    share_id: UUID
    operator: OperatorReq
    request_meta: RequestMeta | None = None


class ListResourceSharesReq(BaseModel):
    module_code: str
    resource_type: str
    resource_id: UUID
    operator: OperatorReq


class ResourceShareResp(BaseModel):
    id: UUID
    module_code: str
    resource_type: str
    resource_id: UUID
    target_kind: ResourceShareTargetKindEnum
    target_id: UUID
    created_at: datetime
    created_by: UUID


# ---------------- 资源转移请求 ----------------

class InitiateResourceTransferReq(BaseModel):
    module_code: str
    resource_type: str
    resource_id: UUID
    target_group_id: UUID
    description: str | None = None
    operator: OperatorReq
    request_meta: RequestMeta | None = None


class DecideResourceTransferReq(BaseModel):
    request_id: UUID
    action: GroupResourceTransferActionEnum
    reason: str | None = None
    operator: OperatorReq
    request_meta: RequestMeta | None = None


class ListResourceTransferRequestsReq(BaseModel):
    module_code: str | None = None
    view: GroupResourceTransferViewEnum = GroupResourceTransferViewEnum.ALL
    operator: OperatorReq


class ResourceTransferResp(BaseModel):
    id: UUID
    module_code: str
    resource_type: str
    resource_id: UUID
    source_group_id: UUID
    target_group_id: UUID
    status: GroupResourceTransferStatusEnum
    description: str | None = None
    invalid_reason: str | None = None
    resolved_at: datetime | None = None
    resolved_by: UUID | None = None
    created_at: datetime
    created_by: UUID
    updated_at: datetime | None = None


class ResourceTransferApprovedResp(BaseModel):
    """转移通过事件转成的公开回调载荷（裸值）。"""
    request_id: UUID
    module_code: str
    resource_type: str
    resource_id: UUID
    source_group_id: UUID
    target_group_id: UUID
    operator_id: UUID
