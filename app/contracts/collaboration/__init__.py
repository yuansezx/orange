"""collaboration 发布的消费侧标准模型 / 共享词汇（参考实现），由 collaboration 定义与维护。

> 定位：
> - 不是 collaboration 运行时的 wire 协议，也不要求 collaboration 本体 import 本包；其
>   `interface/python` 继续维护并返回自己的 wire DTO（`GroupRefResp`、`GroupScopeResp`、
>   `UpsertGroupResourceReq` 等）。
> - 模块可在 adapter 边界把 collaboration 返回的响应映射成本契约模型（含 UUID → 契约 VO）；
>   之后 application / domain 直接使用契约类型与枚举。
> - **`GroupId` 是共享词汇**：消费模块直接 import 同一类，不要复制 / 子类化 / 退回裸 UUID。
> - collaboration 是集中式决策：本契约**只放词汇与消费侧标准模型**，不含任何判定逻辑、
>   权限公式或装饰器语义（判定仍经 adapter 调 collaboration 公开 API）。
> - 契约与 collaboration 真实输出形状的一致性由契约测试锚定。
> 约束：本包不得 import `app.collaboration` 或服务依赖（fastapi / tortoise / redis / settings 等）；
> 可依赖 `app.contracts.iam`（共享 `UserId` 等词汇）。
>
> 目录按**消费模块中的放置位置**组织：
>   application/common/{dto,enums}.py
>   domain/shared/value_objects.py

公开面只从本文件导出。
"""
from app.contracts.collaboration.application.common.dto import (
    GroupRef,
    GroupRoleEntry,
    GroupScope,
    ResourceShare,
)
from app.contracts.collaboration.application.common.enums import (
    GroupCapabilityEnum,
    GroupRoleEnum,
    GroupStatusEnum,
    GroupVisibilityEnum,
    ResourcePermissionEnum,
    ResourceShareTargetKindEnum,
)
from app.contracts.collaboration.domain.shared.value_objects import (
    GroupId,
    ResourceShareId,
)

__all__ = [
    'GroupCapabilityEnum',
    'GroupId',
    'GroupRef',
    'GroupRoleEntry',
    'GroupRoleEnum',
    'GroupScope',
    'GroupStatusEnum',
    'GroupVisibilityEnum',
    'ResourcePermissionEnum',
    'ResourceShare',
    'ResourceShareId',
    'ResourceShareTargetKindEnum',
]
