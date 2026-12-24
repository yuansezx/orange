"""API Key 管理用例的应用层 DTO。"""
from datetime import datetime

from pydantic import BaseModel, Field

from app.iam.domain.api_key.entities import ApiKey
from app.iam.domain.api_key.enums import ApiKeyStateEnum
from app.iam.domain.resource.enums import PermissionSurfaceEnum
from app.iam.domain.shared.enums import DataScopeEnum, StatusEnum
from app.iam.domain.shared.value_objects import ApiKeyId, DeptId, UserId


class CreateApiKeyIn(BaseModel):
    name: str
    scopes: list[str]
    data_scope_kind: DataScopeEnum = DataScopeEnum.ALL
    data_scope_dept_ids: list[DeptId] = Field(default_factory=list)
    # 省略 = 默认 90 天；显式 null = 不限期
    expires_at: datetime | None = None


class UpdateApiKeyIn(BaseModel):
    """PUT 全量替换可编辑字段；`expires_at=None` 表示不限期。"""
    name: str
    scopes: list[str]
    data_scope_kind: DataScopeEnum
    data_scope_dept_ids: list[DeptId] = Field(default_factory=list)
    expires_at: datetime | None = None


class ApiKeyOut(BaseModel):
    id: ApiKeyId
    name: str
    token_masked: str
    scopes: list[str]
    data_scope_kind: DataScopeEnum
    data_scope_dept_ids: list[DeptId]
    status: StatusEnum
    # 派生状态：吊销 > 过期 > 停用 > 有效
    state: ApiKeyStateEnum
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    last_used_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None
    deleted_at: datetime | None = None


class ApiKeyCreatedOut(ApiKeyOut):
    token: str  # 明文仅创建时返回一次


class ApiKeyAdminOut(ApiKeyOut):
    user_id: UserId
    username: str | None = None
    nickname: str | None = None


class GetApiKeysIn(BaseModel):
    user_id: UserId | None = None
    state: ApiKeyStateEnum | None = None
    deleted: bool = False  # True = 管理侧回收站


class ApiKeyHardDeleteSnapshot(BaseModel):
    """彻底删除前的完整快照——**不含 token_hash**，避免凭据摘要进入审计日志。"""
    id: ApiKeyId
    user_id: UserId
    name: str
    token_masked: str
    scopes: list[str]
    data_scope_kind: DataScopeEnum
    data_scope_dept_ids: list[DeptId]
    status: StatusEnum
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    deleted_at: datetime | None = None
    deleted_by: UserId | None = None
    last_used_at: datetime | None = None
    created_at: datetime

    @classmethod
    def from_key(cls, key: ApiKey) -> 'ApiKeyHardDeleteSnapshot':
        return cls(
            id=key.id,
            user_id=key.user_id,
            name=key.name,
            token_masked=key.token_masked,
            scopes=sorted(key.scopes),
            data_scope_kind=key.data_scope_kind,
            data_scope_dept_ids=sorted(key.data_scope_dept_ids, key=lambda d: str(d.value)),
            status=key.status,
            expires_at=key.expires_at,
            revoked_at=key.revoked_at,
            deleted_at=key.deleted_at,
            deleted_by=key.deleted_by,
            last_used_at=key.last_used_at,
            created_at=key.created_at,
        )


class RecyclePolicyOut(BaseModel):
    """用户侧回收站展示策略。"""
    retention_days: int


class PermissionCandidateOut(BaseModel):
    code: str
    action: str
    name: str
    surface: PermissionSurfaceEnum | None = None


class ResourceCandidateOut(BaseModel):
    module: str
    resource: str
    name: str
    permissions: list[PermissionCandidateOut]
