from datetime import datetime

from pydantic import BaseModel, Field

from app.iam.application.common.dto import AuditOut, DeptRefOut
from app.iam.domain.role.entities import Role
from app.iam.domain.role.enums import RoleSortFieldEnum
from app.iam.domain.shared.enums import DataScopeEnum, SortOrderEnum, StatusEnum
from app.iam.domain.shared.value_objects import DeptId, PermissionId, RoleId, UserId


class GetRolesIn(BaseModel):
    page_size: int
    page: int
    keyword: str | None = None                          # code / name 模糊
    status: StatusEnum | None = None
    deleted: bool = False                               # True = 只看回收站
    sort_by: RoleSortFieldEnum = RoleSortFieldEnum.CREATED_AT
    order: SortOrderEnum = SortOrderEnum.DESC


class CreateRoleIn(BaseModel):
    code: str
    name: str
    data_scope: DataScopeEnum
    description: str | None = None
    status: StatusEnum = StatusEnum.ACTIVE
    permission_ids: list[PermissionId]
    dept_ids: list[DeptId]


class UpdateRoleIn(BaseModel):
    """整体替换角色（PUT 语义）：传什么就设成什么，含权限集 / 数据范围部门集。"""
    id: RoleId
    name: str
    data_scope: DataScopeEnum
    description: str | None = None
    status: StatusEnum
    permission_ids: list[PermissionId]
    dept_ids: list[DeptId]


class RoleHardDeleteSnapshot(BaseModel):
    """角色物理删除前的完整快照——行与关系被删后只能靠审计追溯。"""
    id: RoleId
    code: str
    name: str
    data_scope: DataScopeEnum
    status: StatusEnum
    description: str | None = None
    permission_ids: list[PermissionId] = Field(default_factory=list)
    custom_dept_ids: list[DeptId] = Field(default_factory=list)
    affected_user_ids: list[UserId] = Field(default_factory=list)

    @classmethod
    def from_role(cls, role: Role, *,
                  affected_user_ids: list[UserId]) -> 'RoleHardDeleteSnapshot':
        return cls(
            id=role.id,
            code=role.code,
            name=role.name,
            data_scope=role.data_scope,
            status=role.status,
            description=role.description,
            permission_ids=sorted(role.permission_ids, key=lambda x: str(x.value)),
            custom_dept_ids=sorted(role.custom_dept_ids, key=lambda x: str(x.value)),
            affected_user_ids=sorted(affected_user_ids, key=lambda x: str(x.value)),
        )


class RoleOut(BaseModel):
    id: RoleId
    code: str
    name: str
    data_scope: DataScopeEnum
    status: StatusEnum
    description: str | None = None
    permission_ids: list[PermissionId] = Field(default_factory=list)
    dept_ids: list[DeptId] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime | None = None
    deleted_at: datetime | None = None


class RoleListItemOut(RoleOut, AuditOut):
    """角色列表项——数据字段 + 审计（平铺）。"""


class RoleDetailOut(RoleOut, AuditOut):
    """角色详情——数据字段 + 审计（平铺）+ 数据范围部门引用（名字+路径）。"""
    dept_refs: list[DeptRefOut] = Field(default_factory=list)
