# 接入 collaboration：契约与建议实践

> 状态：**推荐指导**，不是平台强制。模块可以按本指南使用 `app/contracts/collaboration`，也可以自建本地模型 + adapter 映射。
> 参考实现：`app/tools`（已接入：端口 `app/tools/application/task/ports.py`、adapter `app/tools/infrastructure/adapters/collaboration_group_adapter.py`、映射测试 `tests/tools/infrastructure/test_collaboration_group_adapter.py`、import 守卫 `tests/tools/test_import_guard.py`）。
> 配套阅读：`docs/iam-integration.md`（身份快照与 `CurrentUser`）、`tmp/知识库/架构/模块边界VO与裸值.md`（VO / 裸值边界约定）。

## 1. 契约是什么

`app/contracts/collaboration` 是 collaboration 发布的**消费侧标准模型 / 共享词汇 / 参考实现**：

- **不是** collaboration 的 wire 协议；collaboration 本体不 import 契约，`interface/python` 继续维护并返回自己的 wire DTO（`GroupRefResp`、`GroupScopeResp`、`UpsertGroupResourceReq` 等）；
- 模块在自己的 **adapter 边界**把 collaboration 响应映射成契约模型；之后 application / domain 直接用契约类型与枚举；
- **collaboration 是集中式决策**：本契约**只放词汇与消费侧标准模型**，不含任何判定逻辑、权限公式、超管旁路或装饰器语义；组内能力 / 资源权限的判定一律经 adapter 调 collaboration 公开 API（`can` / `can_resource` / `list_allowed` / `get_group_scope` 等），不要在模块本地重写一份能力矩阵。

### 契约里有什么

```
app/contracts/collaboration/
├── __init__.py                        # 唯一公开面
├── application/common/
│   ├── dto.py                         # GroupRef / GroupRoleEntry / GroupScope / ResourceShare
│   └── enums.py                       # GroupStatusEnum / GroupRoleEnum / GroupVisibilityEnum
│                                      # GroupCapabilityEnum / ResourcePermissionEnum
│                                      # ResourceShareTargetKindEnum
└── domain/shared/
    └── value_objects.py               # GroupId / ResourceShareId
```

- **`GroupId` 是共享词汇**：消费模块直接 import 同一个 `GroupId` 使用（如 domain 实体字段 `Task.group_id: GroupId | None`）；不要复制、子类化或退回裸 UUID。
- **`GroupRoleEnum` / `GroupStatusEnum` / `GroupVisibilityEnum`**：组的领域词汇（角色展示值、生命周期状态、资源内容可见性）；
- **`GroupCapabilityEnum` / `ResourcePermissionEnum`**：调 collaboration 判定 API 的权限调用词汇（provider 全量能力；`view` / `edit`，以及 `shared`——经共享可见，用于 `list_allowed` 查「共享给我的资源 id」）；
- **`GroupRef`**：`{ id: GroupId, name, status, deleted }`（含已删组，`deleted` 供消费方判断是否还能作为归属 / 共享目标）；
- **`GroupScope` / `GroupRoleEntry`**：`get_group_scope` / `resolve_roles` 对应的消费侧标准模型（`GroupScope.user_id` 使用共享词汇 `contracts.iam.UserId`）；
- **`ResourceShare` / `ResourceShareId` / `ResourceShareTargetKindEnum`**：资源共享记录（只读、不传递）与受众类型（`user` / `group`）；对应 `list_resource_shares` / `share_resource` 的消费模型。

### 契约里没有什么

- 转移相关枚举与 DTO——尚未接入，接入时再扩；
- collaboration `interface/python` 的 wire DTO（`GroupRefResp`、`GroupScopeResp`、`GroupRoleResp`、`UpsertGroupResourceReq`、`OperatorReq`、`ShareResourceReq` 等）；
- `GroupOwnerKindEnum` 等暂无消费方的词汇；
- 任何判定函数、权限公式、`can` 的本地实现、超管旁路开关；
- 模块自己的异常类与错误码。

## 2. 超管原则（必须遵守）

collaboration 是**集中式授权**，拿裸 `user_id` 判定，既不知道调用方用户是否超管、也不知道调用发生在模块的用户侧还是管理侧，本也不该打听。因此：

- **collaboration 的集中判定只返回引擎事实**：`can` / `can_resource` / `list_allowed` / `get_group_scope` / `get_group_role` 等不带超管旁路，也不接受 `is_super_admin` / 侧别之类入参；
- **超管旁路只属于入口策略**：平台功能码门禁（iam `CurrentUser.has_permission`，管理侧动作走 `admin_*` 通道）可以在入口旁路；collaboration 用户侧不因超管身份放大权限；
- 模块若将来要在自己的用户侧给超管开特权，由模块用本地 iam 快照在**自己的用例入口**决定（知道自己在哪一侧）；若需要超管治理任意组，应在 collaboration 管理侧补显式 `admin_*` 用例，而不是在用户侧留隐式旁路；
- 不要把 collaboration 的管理侧能力（组列表 / 恢复 / 硬删等）理解成用户侧组能力；两者是独立通道。

背景与取舍见决策 `tmp/知识库/决策/20261217-协作超管旁路归入口策略.md`。

## 3. 模块需要自己保留的

- `GroupCollaborationPort` + 对应 adapter（调 collaboration 公开 Python API，做响应映射与异常翻译）；
- 模块的异常与错误码；
- 模块自己的领域模型与业务规则（组能力判定结果只是事实输入，不替代模块自身业务规则）；
- 事件订阅回调（在 `bootstrap.py` 注册）。

## 4. 接入步骤

### 4.1 import 与依赖方向

- 模块 application / domain 可以 import `app.contracts.collaboration` 与 `app.contracts.iam`；
- **不得** import `app.collaboration`（领域 / 应用 / 端口 / schema 都不要直接依赖提供方）；
- 只有模块的 **infrastructure adapter / bootstrap** 可以调用 `app.collaboration.interface.python`；
- 跨模块 ID 在 wire 上传裸值：调 collaboration 公开 API 时传契约 VO 的 `.value`（`UUID` / 字符串），收到响应后用 `model_validate(resp.model_dump())` 映射；不要把 collaboration 的 VO 实例按属性直接传进模块 application / domain。

### 4.2 定义应用端口

用契约类型定义端口，例如：

```python
# application/.../ports.py
from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from app.contracts.collaboration import (
    GroupCapabilityEnum, GroupId, GroupRef, GroupScope, GroupVisibilityEnum,
)
from app.contracts.iam import UserId


class GroupCollaborationPort(ABC):

    @abstractmethod
    async def can_create_resource(self, user_id: UserId, group_id: GroupId) -> bool: ...

    @abstractmethod
    async def can_view_resource(self, user_id: UserId, resource_id: UUID) -> bool: ...

    @abstractmethod
    async def can_edit_resource(self, user_id: UserId, resource_id: UUID) -> bool: ...

    @abstractmethod
    async def list_viewable_resource_ids(self, user_id: UserId) -> list[UUID]: ...

    @abstractmethod
    async def list_editable_resource_ids(self, user_id: UserId) -> list[UUID]: ...

    @abstractmethod
    async def get_scope(self, user_id: UserId) -> GroupScope: ...

    @abstractmethod
    async def get_group_refs(self, group_ids: list[GroupId]) -> list[GroupRef]: ...

    @abstractmethod
    async def upsert_resource(self, *, group_id: GroupId, resource_id: UUID,
                              created_by: UserId, resource_created_at: datetime,
                              visibility: GroupVisibilityEnum) -> None: ...

    @abstractmethod
    async def remove_resource(self, *, resource_id: UUID,
                              operator_id: UserId | None) -> None: ...
```

（实际端口按模块需要定义；能力名用 `GroupCapabilityEnum`、资源权限用 `ResourcePermissionEnum`，不再硬编码字符串。）

### 4.3 写 adapter

```python
# infrastructure/adapters/collaboration_group_adapter.py
from app.collaboration.interface.python import (
    RemoveGroupResourceReq,
    UpsertGroupResourceReq,
    can,
    can_resource,
    get_group_refs,
    get_group_scope,
    list_allowed,
    remove_group_resource,
    upsert_group_resource,
)
from app.contracts.collaboration import (
    GroupCapabilityEnum, GroupId, GroupRef, GroupScope, ResourcePermissionEnum,
)
from app.contracts.iam import UserId

MODULE_CODE = 'tools'
RESOURCE_TYPE = 'task'


class CollaborationGroupAdapter(GroupCollaborationPort):

    async def can_create_resource(self, user_id: UserId, group_id: GroupId) -> bool:
        return await can(
            user_id.value,
            group_id.value,
            GroupCapabilityEnum.RESOURCE_CREATE.value,
        )

    async def can_view_resource(self, user_id: UserId, resource_id: UUID) -> bool:
        return await can_resource(
            user_id=user_id.value,
            module_code=MODULE_CODE,
            resource_type=RESOURCE_TYPE,
            resource_id=resource_id,
            permission=ResourcePermissionEnum.VIEW.value,
        )

    async def get_scope(self, user_id: UserId) -> GroupScope:
        resp = await get_group_scope(user_id.value)
        # 提供方 response schema 用提供方 VO；先 model_dump() 成裸值再映射契约模型
        return GroupScope.model_validate(resp.model_dump())

    async def get_group_refs(self, group_ids: list[GroupId]) -> list[GroupRef]:
        if not group_ids:
            return []
        resps = await get_group_refs([group_id.value for group_id in group_ids])
        return [GroupRef.model_validate(resp.model_dump()) for resp in resps]

    async def upsert_resource(self, *, group_id: GroupId, resource_id: UUID,
                              created_by: UserId, resource_created_at: datetime,
                              visibility) -> None:
        # Req schema 字段可写提供方 VO；传裸值时 pydantic 自动转换
        await upsert_group_resource(UpsertGroupResourceReq(
            group_id=group_id.value,
            module_code=MODULE_CODE,
            resource_type=RESOURCE_TYPE,
            resource_id=resource_id,
            created_by=created_by.value,
            resource_created_at=resource_created_at,
            visibility=visibility.value,
        ))
```

要点：

- **入参**：普通 Python API 函数没有 pydantic 自动转换，先取 `.value`（契约 VO → 裸值）再调用；
- **出参**：提供方 response schema 字段用自己的 VO / 枚举（`GroupRefResp`、`GroupScopeResp` 等）；adapter 用 `ContractModel.model_validate(resp.model_dump())` 映射成契约模型（`model_dump()` 是裸值），不要把提供方 VO 对象按属性直接交给 application / domain；
- **资源权限**：`can_resource` / `list_allowed` 的 `permission` 传 `ResourcePermissionEnum.VIEW/EDIT.value`；`can` 的 `capability` 传 `GroupCapabilityEnum` 的值；
- **可见性映射**：模块自己的内容可见性枚举（如 `TaskVisibilityEnum`）与组可见性不是同一概念；调用 collaboration 登记组资源时只把组分支映射到 `GroupVisibilityEnum`（`GroupVisibilityEnum(visibility.value)`），部门分支不传 collaboration；
- **异常**：模块只认自己的端口错误语义；如需把 collaboration 的 `BusinessBaseException` 翻译成模块异常，只按 `BusinessBaseException.code` 在 adapter 里翻译需要翻译的那类，不 import collaboration 的异常类，其余原样上抛；
- **写事务**：`upsert_group_resource` / `remove_group_resource` 应在调用方业务事务内调用（同库时与业务行原子提交）；不要放在事务外的后台任务里。

### 4.4 在 application / domain 中使用契约类型

- domain 实体 / 仓储 / DTO 的组 ID 用 `GroupId`，用户 ID 用 `contracts.iam.UserId`（需要持久化时在仓储 mapper 转成数据库裸 UUID）；
- 能力 / 权限 / 可见性 / 角色 / 状态用契约枚举；
- 从 collaboration 拿到的 `GroupScope` / `GroupRef` 直接用契约字段（`scope.governance_group_ids` 等是 `frozenset[GroupId]`，不要再和裸 UUID 比较）；
- `get_group_scope` / `resolve_roles` 是展示/范围辅助：授权判定仍以具体能力为准，不要用角色值替代 `can` / `can_resource`。

### 4.5 生命周期事件订阅

在模块 `bootstrap.py` 注册（系统维护路径，不检查模块功能权限；授权已在解散 / 恢复 / 硬删命令处校验）：

```python
from app.collaboration.interface.python import (
    register_group_dissolved_listener,
    register_group_hard_deleted_listener,
    register_group_restored_listener,
)
from app.contracts.collaboration import GroupId
from app.contracts.iam import UserId

async def _on_group_dissolved(group_id: UUID, operator_id: UUID) -> None:
    await get_task_cleanup_service().group_dissolved(
        GroupId(group_id), UserId(operator_id))
```

- 回调参数是裸 `(group_id, operator_id)` UUID；adapter / bootstrap 边界包成 `GroupId` / `UserId` 后再进模块；
- 投递保证是 at-least-once（outbox + relay），**回调必须幂等**；乱序/重试安全；
- `GroupDissolved` / `GroupRestored` / `GroupHardDeleted` 的语义：解散软删资源、恢复按模块保留期决定是否复活、硬删物理清理模块资源（collaboration 不跨模块删模块数据）；
- 资源转移通过事件 `register_resource_transfer_approved_listener` 的回调载荷是提供方 schema（字段为提供方 VO），在 adapter 边界按 `model_dump()` / `.value` 取值后转模块自己的类型；转移消费模型待接入时再扩契约。

### 4.6 资源共享（只读）与复制（模块功能）

- **共享**：`share_resource` / `unshare_resource` / `list_resource_shares`（公开 Python API），共享是**本体可见、只读、不传递**；只有资源**归属组的 manager/owner** 可发起、撤销（`resource_share` / `resource_share_group` 能力）与查看（`resource_manage_any`）。共享行持久化、按 `(module_code, resource_type, resource_id, target_kind, target_id)` 唯一，撤销软删、重加复活；审计在 collaboration 侧写，`ShareResourceReq` / `UnshareResourceReq` 可带 `resource_name` 仅用于审计 `target_name`（collaboration 不存资源名；不传则审计目标只显示复合引用）。
- **「共享给我」**：`list_allowed(..., permission='shared')`（引擎 `resource.shared` = `viewer_user + viewer_group->direct_view`）返回经共享可见的资源 id；模块可据此在列表/详情上标注「共享」来源。它只表示查看路径，不授予编辑权。
- **分享（复制）**：平台不设「分享」流程或表；collaboration 只提供源侧能力 `resource_copy`（归属组 manager/owner）。复制本身是**模块功能**——模块在模块自己的创建权限下新建资源（自带归属组/创建者/可见性），复制哪些内容、复制到哪里由模块决定；同组另存同理，不写 `viewer_*` 边。
- 发起调用的 `operator` 用 `OperatorReq(user_id, auth_method, api_key_id)`（字段类型与契约 `contracts.iam` 一致）；调用传裸值，响应用 `ResourceShare.model_validate(resp.model_dump())` 映射。

### 4.7 域 / 应用层如何写组能力判断

推荐把能力判断统一收在模块的组协作端口 / 服务方法里，参数用契约类型，避免业务代码里出现字符串能力名或裸 group id：

```python
if not await self.group_collab.can_create_resource(
        current_user.user_id, group_id):
    raise ToolsPermissionDeniedException('无权在该协作组创建任务')
```

## 5. 测试建议

- adapter 映射测试：用 provider response 模型构造响应（或 fake `interface/python` 函数）→ 断言得到契约模型类型与值；
- 端口 fake 测试：application 用例用 fake `GroupCollaborationPort`，不要连真实 collaboration / SpiceDB；
- import 守卫：模块 application / domain 不得 import `app.collaboration`；
- 契约一致性由 `tests/contracts/test_collaboration_contract.py` 平台测试锚定（枚举值对齐、`GroupRef` / `GroupScope` 映射、import 守卫）；
- 模块侧参考 `tests/tools/infrastructure/test_collaboration_group_adapter.py`（adapter 映射 / 能力与权限值 / 可用组过滤 / 请求裸值 / 异常翻译）与 `tests/tools/test_import_guard.py`（application / domain 不 import `app.collaboration` / `app.iam`）；
- 事件回调幂等测试（重复投递 / 乱序）。

## 6. 边界与演进

- 契约由 collaboration 定义维护；修改共享词汇或标准模型须同步契约测试与各模块映射；
- 契约不得 import `app.collaboration` 或服务依赖；可依赖 `app.contracts.iam`（共享 `UserId` 等词汇）；
- 独立进程 / HTTP / SDK 版本化需求出现后再扩展 transport 与 wire DTO，不在契约里预建；
- 分享 / 转移在模块真实接入时，再把对应枚举与消费侧标准模型加进契约（只放词汇 / 标准模型，判定仍集中调 collaboration）；共享已随 tools 接入扩入契约（`ResourceShare*`）。
