from datetime import datetime

from pydantic import BaseModel, Field

from app.iam.application.common.dto import OperatorOut
from app.iam.domain.resource.entities import Permission, Resource
from app.iam.domain.resource.enums import PermissionSurfaceEnum, SourceTypeEnum
from app.iam.domain.shared.enums import StatusEnum
from app.iam.domain.shared.value_objects import PermissionId, ResourceId


class RegisterPermissionIn(BaseModel):
    action: str
    name: str
    description: str | None = None
    # 管理侧 / 用户侧；None = 未标注（第三方模块可以不给）
    surface: PermissionSurfaceEnum | None = None


class RegisterResourceIn(BaseModel):
    module: str
    code: str
    name: str
    description: str | None = None
    permissions: list[RegisterPermissionIn] = Field(default_factory=list)


class CreateResourceIn(BaseModel):
    module: str
    code: str
    name: str
    description: str | None = None
    status: StatusEnum = StatusEnum.ACTIVE


class CreatePermissionIn(BaseModel):
    resource_id: ResourceId
    action: str
    name: str
    description: str | None = None
    status: StatusEnum = StatusEnum.ACTIVE
    surface: PermissionSurfaceEnum | None = None


class UpdateResourceIn(BaseModel):
    """后台可改的只有展示字段与状态；module/code 是身份，不可改。"""
    id: ResourceId
    name: str
    description: str | None = None
    status: StatusEnum


class UpdatePermissionIn(BaseModel):
    """后台可改的只有展示字段、状态与侧；action 是身份，不可改。

    `surface` 未提供 = 不变；显式 null = 清为未标注。
    """
    id: PermissionId
    name: str
    description: str | None = None
    status: StatusEnum
    surface: PermissionSurfaceEnum | None = None


class CatalogPermissionOut(BaseModel):
    id: PermissionId
    action: str
    key: str  # module:resource:action
    name: str
    description: str | None = None
    status: StatusEnum
    surface: PermissionSurfaceEnum | None = None


class CatalogResourceOut(BaseModel):
    id: ResourceId
    module: str
    code: str
    key: str  # module:resource
    name: str
    description: str | None = None
    status: StatusEnum
    permissions: list[CatalogPermissionOut] = Field(default_factory=list)


class CatalogModuleOut(BaseModel):
    module: str
    resources: list[CatalogResourceOut] = Field(default_factory=list)


class CatalogOut(BaseModel):
    modules: list[CatalogModuleOut] = Field(default_factory=list)


class PermissionOut(BaseModel):
    """权限读模型（数据 + 审计，平铺）。"""
    id: PermissionId
    resource_id: ResourceId
    action: str
    key: str
    name: str
    description: str | None = None
    status: StatusEnum
    surface: PermissionSurfaceEnum | None = None
    permission_type: SourceTypeEnum
    created_at: datetime
    updated_at: datetime | None = None
    deleted_at: datetime | None = None
    created_by: OperatorOut | None = None
    updated_by: OperatorOut | None = None
    deleted_by: OperatorOut | None = None


class PermissionListItemOut(PermissionOut):
    """扁平权限列表项：在权限读模型上补所属资源上下文（权限回收站用）。"""
    resource_key: str
    resource_name: str


class PermissionHardDeleteSnapshot(BaseModel):
    """权限物理删除前的完整快照——行被删后只能靠审计追溯。"""
    id: PermissionId
    resource_id: ResourceId
    resource_key: str
    action: str
    name: str
    description: str | None = None
    status: StatusEnum
    permission_type: SourceTypeEnum
    surface: PermissionSurfaceEnum | None = None
    deleted_at: datetime | None = None

    @classmethod
    def from_permission(cls, resource: Resource, permission: Permission) -> 'PermissionHardDeleteSnapshot':
        return cls(
            id=permission.id,
            resource_id=permission.resource_id,
            resource_key=resource.full_code(),
            action=permission.action,
            name=permission.name,
            description=permission.description,
            status=permission.status,
            permission_type=permission.permission_type,
            surface=permission.surface,
            deleted_at=permission.deleted_at,
        )


class ResourceHardDeleteSnapshot(BaseModel):
    """资源物理删除前的完整快照（含聚合内全部权限，含此前单独删除的）。"""
    id: ResourceId
    module: str
    code: str
    key: str
    name: str
    description: str | None = None
    status: StatusEnum
    resource_type: SourceTypeEnum
    created_at: datetime
    deleted_at: datetime | None = None
    permissions: list[PermissionHardDeleteSnapshot] = Field(default_factory=list)

    @classmethod
    def from_resource(cls, resource: Resource) -> 'ResourceHardDeleteSnapshot':
        return cls(
            id=resource.id,
            module=resource.module,
            code=resource.code,
            key=resource.full_code(),
            name=resource.name,
            description=resource.description,
            status=resource.status,
            resource_type=resource.resource_type,
            created_at=resource.created_at,
            deleted_at=resource.deleted_at,
            permissions=sorted(
                (PermissionHardDeleteSnapshot.from_permission(resource, p)
                 for p in resource.permissions),
                key=lambda p: p.action,
            ),
        )


class ResourceOut(BaseModel):
    """资源读模型（数据 + 审计 + 聚合内权限）。"""
    id: ResourceId
    module: str
    code: str
    key: str
    name: str
    description: str | None = None
    status: StatusEnum
    resource_type: SourceTypeEnum
    created_at: datetime
    updated_at: datetime | None = None
    deleted_at: datetime | None = None
    created_by: OperatorOut | None = None
    updated_by: OperatorOut | None = None
    deleted_by: OperatorOut | None = None
    permissions: list[PermissionOut] = Field(default_factory=list)
