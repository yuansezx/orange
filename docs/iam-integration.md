# 接入 iam：契约与建议实践

> 状态：**推荐指导**，不是平台强制。模块可以按本指南使用 `app/contracts/iam`，也可以自建本地模型 + adapter 映射。
> 参考实现：`app/monitor`（已接入）。

## 1. 契约是什么

`app/contracts/iam` 是 iam 发布的**消费侧标准模型 / 共享词汇 / 参考实现**：

- **不是** iam 的 wire 协议；iam `interface/python` 继续维护并返回自己的 DTO（`CurrentUserResp`、`UserRefResp`、`RegisterResourceReq` 等），iam 本体不 import 契约；
- 模块在自己的 **adapter 边界**把 iam 响应映射成契约模型，之后 application / domain 直接用契约类型和判定语义。

### 契约里有什么

```
app/contracts/iam/
├── application/common/
│   ├── dto.py         # CurrentUser / AuthContext（含 has_permission）
│   ├── enums.py       # UserTypeEnum / AuthMethodEnum
│   └── decorators.py  # requires_permission / requires_session（deny 注入）
└── domain/shared/
    ├── enums.py       # DataScopeEnum
    └── value_objects.py # UserId/RoleId/DeptId/ApiKeyId、RoleSummary/DeptSummary、DataScopeSpec
```

- **ID 值对象是共享词汇**：模块直接 import 同一个 `UserId` / `DeptId` / `RoleId` 使用；不要复制、子类化或退回裸 UUID（值对象的作用就是类型防呆）。
- **快照与判定语义**：`CurrentUser.has_permission`（DNF + 超管旁路）、`requires_permission` / `requires_session`、`DataScopeSpec`。这些是分布式授权（iam 发快照、消费方本地判定）需要的消费侧语义。

### 契约里没有什么

- iam 的聚合、仓储、应用服务——这些永不进契约；
- iam `interface/python` 已暴露的 wire DTO：`RegisterResourceReq` / `RegisterPermissionReq` / `UserRefResp` / `DeptRefResp` / `PermissionSurfaceEnum` / `CurrentUserResp` 等；
- 模块自己的异常类与错误码——模块保留自己的命名空间。

## 2. 模块需要自己保留的

- `AuthenticationPort` + `AuthenticationAdapter`（对接 iam、异常翻译）；
- 模块的异常与错误码（如 `MONITOR_UNAUTHENTICATED` / `MONITOR_PERMISSION_DENIED`）；
- 模块自己的领域模型与业务规则；
- 资源目录声明、用户/部门引用查询仍走 iam 公开 Python API（或未来 HTTP）。

## 3. 接入步骤

### 3.1 认证 Port 与 Adapter

模块定义自己的端口，返回契约 `CurrentUser`：

```python
# application/common/ports.py
from app.contracts.iam import CurrentUser

class AuthenticationPort(ABC):
    @abstractmethod
    async def authenticate(self, token: str) -> CurrentUser: ...
```

Adapter 调 iam 公开 API，并把响应映射成契约模型：

```python
# infrastructure/adapters/authentication_adapter.py
from app.contracts.iam import CurrentUser
from app.core.exceptions import BusinessBaseException
from app.iam.interface.python import get_current_user as iam_get_current_user

class AuthenticationAdapter(AuthenticationPort):

    async def authenticate(self, token: str) -> CurrentUser:
        try:
            resp = await iam_get_current_user(token)
        except BusinessBaseException as exc:
            if exc.code == 'IAM_INVALID_TOKEN':
                raise ModuleUnauthenticatedException('无效令牌') from exc
            raise
        # iam 响应 schema → 契约消费侧模型；字段同名，裸 UUID 自动转契约 VO
        return CurrentUser.model_validate(resp.model_dump())
```

- 映射只放在 adapter / infrastructure 层；application / domain 不 import `app.iam`；
- 独立进程时将 adapter 内的调用换成 HTTP 客户端即可，上层不变。

### 3.2 HTTP 身份提取

HTTP 边界的 `get_current_user` 只做 Bearer token 提取并交给 `AuthenticationPort`，返回契约 `CurrentUser`。接口层只提取身份，不判权限。

### 3.3 功能权限装饰器

模块保留薄包装，注入自己的拒绝异常（错误码仍是模块命名空间）：

```python
from app.contracts.iam import requires_permission as _requires_permission
from app.monitor.application.common.exceptions import MonitorPermissionDeniedException

def requires_permission(*groups: str | tuple[str, ...]):
    return _requires_permission(*groups, deny=MonitorPermissionDeniedException)
```

`requires_session` 同理（敏感管理接口只允许交互式会话；按需包装）。

应用服务方法写 `current_user: CurrentUser` 参数，装饰器按名绑定。

### 3.4 数据权限与部门快照

- 直接读 `current_user.data_scope_spec`（`DataScopeSpec`）和 `current_user.dept`（`DeptSummary` 含祖先链）；
- `DataScopeSpec` → 模块自己的查询过滤条件（模块持久化层翻译），不要直接调 iam 的查询服务；
- 数据范围解析、快照构建仍由 iam 完成，模块只读快照。

### 3.5 资源/权限目录声明

模块 `bootstrap.py` 继续使用 iam `interface/python` 暴露的 DTO 与注册接口：

```python
from app.iam.interface.python import (
    PermissionSurfaceEnum,
    RegisterPermissionReq,
    RegisterResourceReq,
    register_module_resources,
)
```

契约不重复这些 wire DTO。

### 3.6 用户/部门引用

需要展示创建人/操作人/部门时，调 iam 公开 API（`get_user_refs` / `get_dept_refs`），由 adapter 映射成模块自己的展示 DTO（或未来 HTTP 接口）；同样不要把引用 DTO 复制进契约。

### 3.7 可选：本地模型与替换缝（seam）

模块不一定要直接 import 契约类型，按需要选一种：

1. **直接 import 契约**：最简单、依赖显式（monitor 当前做法）。
2. **本地门面 / 别名**：模块内部统一从自己的 `application/common/dto.py` 取类型，而该文件先把契约类型引进来：
   ```python
   # application/common/dto.py
   from app.contracts.iam import CurrentUser as _CurrentUser

   CurrentUser = _CurrentUser
   ```
   好处是留了一个**替换缝**：现在与契约同型、零转换；以后想换成本地模型/包装类/映射模型，只改这一个文件，调用点不用大面积重构。
   
   注意它只是替换缝，不是“语义变化的隔离”：别名期间契约字段/行为变化仍直接生效。换成本地继承时要注意 Pydantic 子类额外字段会进 schema/序列化、`isinstance` 不对称；枚举不可继承，若真要把枚举换成本地定义，需要在边界做值转换（ID VO 换成本地类也会失去跨模块同一类型的防呆）。
3. **完整 ACL**：本地定义模型 + adapter 在边界映射契约/iam 响应；模块完全脱离契约类型，隔离最彻底，但模型和映射成本最高。

平台不强制哪一种；优先按模块是否预期与契约分叉来选择。

## 4. 异常翻译建议

Adapter 里**建议**把 iam 的“无效令牌”翻译成模块自己的未认证异常：

- iam 的 `InvalidTokenException` 是 `BusinessBaseException`（`kind=UNAUTHENTICATED`），不翻译也会被全局异常处理映射成 401；
- 但不翻译会把 iam 的错误码/文案泄漏到模块的 HTTP 响应：同一个模块接口的未认证错误可能出现 `MODULE_UNAUTHENTICATED`（缺 Authorization 头）与 `IAM_INVALID_TOKEN`（令牌无效）两套码；模块对外错误契约应与 iam 解耦；
- 以后认证改用 HTTP 客户端，或 iam 调整异常类/错误码时，只有 adapter 需要跟着改；
- **只翻译需要翻译的那一类**（如无效令牌 → 模块未认证异常），其余 `BusinessBaseException` 原样上抛，不要吞掉；
- 按跨模块约定用 `BusinessBaseException.code` 区分（`'IAM_INVALID_TOKEN'`），不 import iam 的异常类。

这既是标准 port/adapter（ACL）的异常翻译职责，也作为第三方模块接入的示范：模块只认自己的端口错误语义。

## 5. 测试建议

参考 `tests/monitor/infrastructure/test_authentication_adapter.py`：

- adapter 映射测试：iam `CurrentUserResp` → 契约 `CurrentUser`（字段、VO 类型、auth、permission）；
- 无效令牌异常翻译测试；
- 模块装饰器语义测试：允许 / 拒绝（模块错误码）/ 超管旁路；
- 后续补全平台级契约一致性测试（iam 输出 → 契约模型可解析/字段对齐）。

## 6. 边界与演进

- 契约由 iam 定义维护；修改共享词汇/判定语义须同步契约测试与各模块映射；
- 契约不得 import `app.iam` 或服务依赖（fastapi / tortoise / redis / settings）；
- 模块 application / domain 可 import `app.contracts.iam`，不得 import `app.iam`（只在 adapter / bootstrap 调 `interface/python`）；
- 独立进程 / HTTP / SDK 版本化需求出现后再扩展 transport 与 wire DTO，不在契约里预建。
- collaboration 是集中式决策（ReBAC 引擎）：其未来契约只共享词汇/DTO，不含本地判定方法；不要在 iam 契约里解决 collaboration 授权问题。
