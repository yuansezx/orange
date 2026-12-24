"""iam 发布的消费侧标准模型 / 共享词汇（参考实现），由 iam 定义与维护。

> 定位：
> - 不是 iam 运行时的 wire 协议，也不要求 iam 本身 import 本包；iam 的 `interface/python`
>   继续维护并返回自己的 DTO（`CurrentUserResp`、`UserRefResp`、`RegisterResourceReq` 等）。
> - 模块可在 adapter 边界把 iam 返回的响应映射成本契约模型（含 UUID → 契约 VO）；
>   之后 application / domain 直接使用契约类型与判定语义。
> - **值对象（`UserId` / `DeptId` …）是共享词汇**：各模块应直接 import 同一类，
>   不要复制 / 子类化 / 退回裸 UUID（类型防呆）。
> - 模块也可以不用契约，自建本地模型 + adapter 映射（完整 ACL）。
> - 契约与 iam 真实输出形状的一致性由契约测试锚定（后续补）。
> 约束：本包不得 import `app.iam` 或任何服务依赖（fastapi / tortoise / redis / settings 等）。
>
> 目录按**消费模块中的放置位置**组织：
>   application/common/{dto,enums,decorators}.py
>   domain/shared/{enums,value_objects}.py

公开面只从本文件导出。
"""
from app.contracts.iam.application.common.decorators import (
    requires_permission,
    requires_session,
)
from app.contracts.iam.application.common.dto import AuthContext, CurrentUser
from app.contracts.iam.application.common.enums import AuthMethodEnum, UserTypeEnum
from app.contracts.iam.domain.shared.enums import DataScopeEnum
from app.contracts.iam.domain.shared.value_objects import (
    ApiKeyId,
    DataScopeSpec,
    DeptId,
    DeptSummary,
    RoleId,
    RoleSummary,
    UserId,
)

__all__ = [
    'ApiKeyId',
    'AuthContext',
    'AuthMethodEnum',
    'CurrentUser',
    'DataScopeEnum',
    'DataScopeSpec',
    'DeptId',
    'DeptSummary',
    'RoleId',
    'RoleSummary',
    'UserId',
    'UserTypeEnum',
    'requires_permission',
    'requires_session',
]
