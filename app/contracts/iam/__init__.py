"""iam 对外的身份/权限契约包（由 iam 定义与维护）。

> 状态：**抽取草案**——内容照 iam 现有定义原样抽出，目录位置与 iam 中一致，
> 尚未回切 iam 与各模块接入。
> 范围：只抽 iam 的 application / domain 中其他模块需要本地复用的部分
> （DDD 不允许跨模块直接 import 对面 application / domain，契约用于突破这层限制）；
> iam 的 `interface/python` 本身已是公开入口，不在此镜像。
> 归属：定义权归 iam；本包只承载纯契约，不得 import `app.iam` 或任何服务依赖
> （fastapi / tortoise / redis / settings 等）。
> 后续：iam 改为依赖本包；monitor / tools / collaboration 删除本地镜像改用本包；
> 独立进程时补 HTTP 客户端与版本分发，才成为真正的 SDK。

公开面只从本文件导出。
"""
from app.contracts.iam.application.common.decorators import (
    requires_permission,
    requires_session,
)
from app.contracts.iam.domain.current_user.entities import AuthContext, CurrentUser
from app.contracts.iam.domain.resource.enums import PermissionSurfaceEnum
from app.contracts.iam.domain.shared.enums import AuthMethodEnum, DataScopeEnum
from app.contracts.iam.domain.shared.value_objects import (
    ApiKeyId,
    DataScopeSpec,
    DeptId,
    DeptSummary,
    RoleId,
    RoleSummary,
    UserId,
)
from app.contracts.iam.domain.user.enums import UserTypeEnum

__all__ = [
    'ApiKeyId',
    'AuthContext',
    'AuthMethodEnum',
    'CurrentUser',
    'DataScopeEnum',
    'DataScopeSpec',
    'DeptId',
    'DeptSummary',
    'PermissionSurfaceEnum',
    'RoleId',
    'RoleSummary',
    'UserId',
    'UserTypeEnum',
    'requires_permission',
    'requires_session',
]
