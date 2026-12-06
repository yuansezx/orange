"""API Key HTTP schema。"""
from pydantic import BaseModel, Field

from app.iam.application.api_key.dto import (
    ApiKeyAdminOut,
    ApiKeyCreatedOut,
    ApiKeyOut,
    CreateApiKeyIn,
    GetApiKeysIn,
    RecyclePolicyOut,
    ResourceCandidateOut,
    UpdateApiKeyIn,
)
from app.iam.domain.shared.value_objects import ApiKeyId


class CreateApiKeyReq(CreateApiKeyIn):
    """创建请求（线格式同 DTO）。"""


class UpdateApiKeyReq(UpdateApiKeyIn):
    """全量更新请求（线格式同 DTO）。"""


class GetApiKeysReq(GetApiKeysIn):
    """管理端列表查询参数（`state` 按派生状态过滤）。"""


class BatchApiKeyIdsReq(BaseModel):
    """批量 API Key 操作入参（吊销 / 彻底删除共用）。"""
    api_key_ids: list[ApiKeyId] = Field(min_length=1, max_length=100)


class ApiKeyResp(ApiKeyOut):
    """API Key 响应（不含明文）。"""


class ApiKeyCreatedResp(ApiKeyCreatedOut):
    """创建响应（明文 token 只出现一次）。"""


class ApiKeyAdminResp(ApiKeyAdminOut):
    """管理端 API Key 响应（含所属用户）。"""


class ScopeCandidateResp(ResourceCandidateOut):
    """可授予权限候选（按资源分组）。"""


class RecyclePolicyResp(RecyclePolicyOut):
    """用户侧回收站展示策略。"""
