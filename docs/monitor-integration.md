# 接入 monitor：审计日志、应用日志与版本信息

> 面向业务模块（平台内置或第三方模块仓）：把「哪些动作要审计、怎么写入、怎么查」接进平台的 `monitor` 模块。
> 平台全局约定与异常/权限规则见根 `CLAUDE.md`；模块仓接入的宿主装配见 `docs/module-repo-integration.md`；认证与权限快照见 `docs/iam-integration.md`。

## 1. monitor 提供什么

`monitor` 只做三件事：

1. **审计日志**：业务模块写入、统一查询（`monitor_audit_log`，只追加，无更新 / 删除）；不自动审计任何业务动作，**审计策略与写入由业务模块决定**。
2. **应用日志读侧**：core 负责 loguru 写入 / 轮转 / 保留 / 冷归档，monitor 只提供归档列表、查看、下载、实时 tail、手动触发归档接口；不做解析 / 检索 / 索引。
3. **系统信息与健康**：版本信息（读平台与各模块版本文件）与公开健康检查。

monitor 的资源/权限目录在自己的 `bootstrap.py` 声明（`audit_log` / `app_log` / `system`，均 `ADMIN` surface；monitor 只有管理侧，路由/权限码暂不加 `admin` 前缀，是已知例外）：

| 权限码 | 用途 |
|---|---|
| `monitor:audit_log:read` | 查询审计日志（HTTP） |
| `monitor:app_log:read` | 归档日志列表 / 查看 / 下载 / tail |
| `monitor:app_log:archive` | 手动触发日志归档 |
| `monitor:system:read` | 查看平台/模块版本信息 |

这些权限是 **monitor 接口的访问权限**，不是业务模块的权限；部署时由 iam 角色授予管理员即可，业务模块无需在自己的目录里重复声明。

## 2. 审计日志写入

### 2.1 公开 API 与字段

唯一写入口是 monitor 的公开 Python API（其他模块只从自己的 infrastructure adapter 调用）：

```python
from app.monitor.interface.python import AuditLogReq, write_audit_log

await write_audit_log(AuditLogReq(
    module='<module>',          # 生产模块名，如 tools / collaboration
    resource='<aggregate>',     # 聚合根/业务资源码，如 task / group / group_member
    action='<action>',          # 动作，如 delete / restore / hard_delete / share / add
    summary='人类可读摘要',
    target_type='task',         # 具体目标类型
    target_id='<uuid / 复合引用>',
    target_name='任务 / 资源展示名',  # 尽量填写（见 2.5）
    result='success',           # 'success' | 'failure'
    # 失败时填 error_code / error_message；成功可省略
    operator_id=..., operator_username=..., operator_nickname=...,
    auth_method='session',      # 'password' | 'session' | 'api_key' | 'oauth'
    api_key_id=None,
    request_id=..., ip=..., user_agent=...,
    detail={...},               # 结构化补充（快照 / before-after / 计数等）
))
```

- `id` 由 monitor 生成（UUIDv7）；`occurred_at` 不传取当前时间；`persisted_at` 是落库时间（由 monitor 记录）。
- `module/resource/action/summary/result` 必填；`summary` 最长 512。
- **角色快照**：`operator_id` / `operator_username` / `operator_nickname` 是写入时的快照；`auth_method` / `api_key_id` 记录单次认证来源（业务动作通常 `session` / `api_key`，登录事件 `password` / `oauth`）。
- **请求元数据**：`request_id` / `ip` / `user_agent` 来自 `RequestMeta`（HTTP 边界用 `core.interface.http.dependencies.get_request_meta` 构造并显式传给写用例；非请求上下文传 `None`）。
- `detail` 放业务补充信息（如 `task_ids`、`count`、`before/after`、`share_id`、`target_kind/target_id` 等）；**不要写入密码、密钥、token 等敏感明文**。
- `key`（审计查询返回）由 `module:resource:action` 派生，不要在写入侧手拼整串。

### 2.2 什么时候审计

原则：**按行为危险性决定，不按成败决定**（决策 `20261203-iam批量删除与审计`、`202610-审计日志`）：

- **高危动作**（彻底删除、批量删除/恢复、治理/权限变更、共享/撤销等）：成功与失败都审计；
- **低危写操作**：成功可选，失败通常走访问日志，不写审计；
- 模块自行决定哪些动作记审计（例如 tools 只对软删 / 恢复 / 彻底删除写审计，其他任务操作不记；collaboration 的组变更、成员变更、共享 / 撤销等写审计）；
- 审计不是访问日志的替代；高频查询 / 普通 4xx 不放审计表。

### 2.3 模块侧标准做法（Port + Adapter）

在模块 `application/common/ports.py` 定义以**调用方语言**表达的端口（操作人上下文 + 请求元数据 + 业务事件字段，不暴露 monitor DTO）；在 `infrastructure/adapters/audit_log_writer_adapter.py` 做防腐映射并调用 `write_audit_log`：

```python
# application/common/ports.py
class AuditLogWriterPort(ABC):
    @abstractmethod
    async def write(self, *,
                    resource: str, action: str, summary: str,
                    current_user: CurrentUser | None = None,
                    operator_id: UserId | None = None,          # 系统维护路径可只给 id
                    request_meta: RequestMeta | None = None,
                    target_type: str | None = None,
                    target_id: str | None = None,
                    target_name: str | None = None,
                    detail: dict[str, Any] | None = None,
                    success: bool = True,
                    error_code: str | None = None,
                    error_message: str | None = None) -> None: ...
```

```python
# infrastructure/adapters/audit_log_writer_adapter.py
from app.monitor.interface.python import AuditLogReq as MonitorAuditLogReq, write_audit_log

class AuditLogWriterAdapter(AuditLogWriterPort):
    async def write(self, *, resource, action, summary, current_user=None,
                    operator_id=None, request_meta=None, target_type=None,
                    target_id=None, target_name=None, detail=None,
                    success=True, error_code=None, error_message=None) -> None:
        auth = current_user.auth if current_user else None
        await write_audit_log(MonitorAuditLogReq(
            module='<module>',
            resource=resource,
            action=action,
            summary=summary,
            target_type=target_type,
            target_id=target_id,
            target_name=target_name,
            operator_id=(current_user.user_id if current_user else operator_id),
            operator_username=current_user.username if current_user else None,
            operator_nickname=current_user.nickname if current_user else None,
            auth_method=auth.method.value if auth else None,
            api_key_id=str(auth.api_key_id.value) if auth and auth.api_key_id else None,
            result='success' if success else 'failure',
            error_code=error_code,
            error_message=error_message,
            request_id=request_meta.request_id if request_meta else None,
            ip=request_meta.ip if request_meta else None,
            user_agent=request_meta.user_agent if request_meta else None,
            detail=detail or {},
        ))
```

要点：

- **只有 adapter / bootstrap 可以 import `app.monitor`**；application / domain 只依赖自己的 `AuditLogWriterPort` 与契约类型（`CurrentUser`、`RequestMeta`、`UserId`）。
- 组合根（`interface/dependences.py`）装配 `get_audit_log_writer()` 注入应用服务；`write` 用例签名带 `request_meta: RequestMeta | None = None`，HTTP 边界传 `RequestMeta`。
- **系统维护路径**（事件订阅清理、后台任务）没有 `CurrentUser`：传 `operator_id`（事件里的 `operator_id`）；adapter 可用 iam 公开 API `get_user_refs` 补 `username/nickname` 快照（失败不影响审计，参考 tools adapter）。
- 完整参考实现：`orange-tools` 的 `app/tools/application/common/ports.py`、`app/tools/infrastructure/adapters/audit_log_writer_adapter.py`、`app/tools/application/task/services.py`（批量删除 / 恢复 / 硬删审计）。

### 2.4 事务与失败语义

- **`write_audit_log` 不自行开事务**：必须由调用方在业务事务内执行——同库（默认连接）时业务成功与审计写入原子提交，业务回滚则审计一并回滚；不要放事务外的后台任务 / 另一个事务里（除非专门设计失败审计）。
- **失败审计**：业务异常回滚后写失败记录需要**另开事务**（rollback 之后另起 `in_transaction`），并 best-effort `try/except` 捕获审计写入异常，避免审计失败掩盖原始错误（参考 tools 的批量失败审计 `_write_batch_failure_audit`）。
- 批量操作的审计约定（平台与 tools 一致）：批量软删 / 恢复写 **1 条聚合审计**；硬删写**逐对象完整快照**；批量软删 / 硬删失败在回滚后写 **1 条批次级失败审计**（`result='failure'`，带上 `error_code` / `error_message`）。
- 审计只追加，不要试图更新 / 删除 `monitor_audit_log`；monitor 没有给模块的删除/修改接口，也不允许模块直接访问 monitor 表。

### 2.5 目标字段（`target_*`）与命名

- `resource` 是**聚合根/稳定业务概念码**（如 `task`、`group`、`group_member`、`group_resource`），不是模块目录名；动作码 `key` = `module:resource:action`。
- 一条审计的「目标」是具体对象：`target_type`（对象类别）+ `target_id`（具体 id / 复合引用）+ `target_name`（**展示名**）。
- **尽量填 `target_name`**：审计列表的「目标」列优先展示 `target_name`，没有才退到 `target_id`。模块资源的展示名模块自己知道，应写进去；不要只留 UUID 或复合 ref。
  - 复合引用示例：collaboration 资源共享审计的 `target_type='group_resource'`、`target_id='{module}/{resource_type}/{resource_id}'`；因为 collaboration 索引不存资源名，模块调用 `share_resource` / `unshare_resource` 时带上 `resource_name`（tools 传任务名）→ 落审计 `target_name`。
  - 成员/用户类审计：`target_name` 写成员昵称（回退 username / 用户 id），summary 也使用展示名，不要只拼 UUID。
- `target_id`、`target_type` 均可在审计查询中做**精确过滤**；`keyword` 模糊匹配 `summary / target_name / operator_username / error_message / request_id`（不包含 `target_id`；按 id 找请用 `target_id` 精确过滤）。

## 3. 审计查询

- HTTP：`GET /api/monitor/audit-logs`，权限 `monitor:audit_log:read`（管理侧，交互式会话；monitor 例外无 `admin` 前缀）。返回值是分页 `PageResult<AuditLogResp>`，字段包含 `id / occurred_at / module / resource / action / key / summary / target_type / target_id / target_name / operator_id / operator_username / operator_nickname / auth_method / api_key_id / result / error_code / error_message / request_id / ip / user_agent / detail`。
- 支持过滤参数（`GetAuditLogsIn`）：`page/page_size`（`page_size ≤ 200`）、`module`、`resource`、`action`、`operator_id`（精确）、`operator_username`（icontains）、`target_type`（精确）、`target_id`（精确）、`auth_method`、`result`、`request_id`（精确）、`keyword`、`occurred_from` / `occurred_to`。
- 前端审计页目前暴露了 `keyword / module / resource / action / operator_username / auth_method / result / 时间范围`；`target_type/target_id/request_id/operator_id` 后端可用，前端可按需补。
- **模块不要直接读 `monitor_audit_log` 表**；需要在自己的模块里提供审计查询（如「我的登录记录」）时，后续应经 monitor 公开查询 API / adapter 并强制服务端过滤本人，不复用 `monitor:audit_log:read`。
- 权限目录：业务模块自己的权限码在各自 bootstrap 声明；审计本身不需要业务模块额外注册任何 monitor 权限。

## 4. 应用日志

应用日志是**整个平台进程一份**，不是模块自建日志体系：

- **写侧归 core**：`core` 初始化 loguru（`app.log` / `error.log` 等），按 `core.logs` 配置做 `rotation` / `retention`；启用 `core.logs.archive` 时 `LogArchiveWorker` 把轮转后的冷文件归档到对象存储（core 自带 `orange-logs` 桶，key 布局 `{instance}/{yyyy}/{MM}/{dd}/{filename}`，由 core 代码拥有，不进模块配置）。
- **模块只需要 `from loguru import logger` 写日志**（core 启动已初始化）；不要自建日志配置、不要按模块写自己的轮转/归档任务、不要把应用日志写进审计表。
- 访问日志（HTTP 请求日志）后续走同一条「热写文件 → 冷存对象存储」路线，**不进审计 DB**；限流 / 封禁由网关/中间件 + Redis 独立负责，模块不处理。
- **读侧归 monitor**（权限 `monitor:app_log:read` / `monitor:app_log:archive`）：

| 接口 | 说明 |
|---|---|
| `GET /api/monitor/app-logs` | 归档日志列表（文件 key / 时间 / 大小等） |
| `GET /api/monitor/app-logs/view?key=` | 查看归档日志文本（超过 5MB 截断并提示下载） |
| `GET /api/monitor/app-logs/download?key=` | 下载归档日志原文件 |
| `GET /api/monitor/app-logs/tail?file=app`（或 `file=error`） | 实时 tail 活跃日志（SSE，只读活跃 `app.log` / `error.log`） |
| `POST /api/monitor/app-logs/archive` | 手动触发冷归档（202；未启用归档返回 409） |

- 定位是**归档 + 搬运 + 原样下载**：不做解析 / 检索 / 索引；排查日志请下载后用本地工具处理。
- 模块不需要为应用日志写自己的端点；如果模块要输出结构化业务事件，用 `logger.info(...)` 即可（是否进审计另按 2.2 判断）。

## 5. 系统信息、健康检查与版本

- **健康检查**：`GET /api/monitor/health`（公开、不鉴权），返回 `{status, module, app_name, app_version}`。
- **版本信息**：`GET /api/monitor/system/versions`，权限 `monitor:system:read`，返回平台版本 + 各模块版本。模块版本来源：
  - 后端：`app/<module>/pyproject.toml` 的 `[project].version`；
  - 前端：`web/src/features/<module>/package.json` 的 `version`。
  - 模块维护这两个位置即可，monitor 不读模块其它文件；平台与模块版本独立、不要求两边数字一致（语义见根 `CLAUDE.md`「版本与发布」）。
- monitor 的接口在 `/api/monitor/*` 下，只有管理侧；模块不要复用 monitor 的路由命名空间，也不要替 monitor 声明资源/权限。

## 6. 接入检查清单

- [ ] `AuditLogWriterPort`（application/common/ports.py）+ `AuditLogWriterAdapter`（infrastructure/adapters/audit_log_writer_adapter.py），adapter 的 `module` 写自己的模块名；
- [ ] 业务写用例在 `async with in_transaction():` 内调审计；失败审计在回滚后另开事务且 best-effort；
- [ ] 高危动作成功 / 失败都审计；低危失败走访问日志；
- [ ] 每次审计都写清 `resource / action / target_type / target_id / target_name`；用户快照与 `request_meta` 从边界透传；系统路径传 `operator_id`；
- [ ] `detail` 不含敏感明文；
- [ ] 不 import monitor 到 application/domain，不直接读 monitor 表；
- [ ] 日志只经 `loguru.logger`；不自建日志配置 / 轮转 / 归档接口；
- [ ] 模块版本分别维护在 `app/<module>/pyproject.toml` 与 `web/src/features/<module>/package.json`。

## 7. 相关文档

- `CLAUDE.md`（审计日志 / 应用日志 / 异常与响应 / 版本与发布）
- `docs/module-repo-integration.md`（模块仓后端与前端接入）
- `docs/iam-integration.md`（`CurrentUser`、功能权限、`requires_permission`）
- 参考实现：`orange-tools` 审计 adapter 与任务批量操作审计；`app/collaboration/application/group_resource_share/services.py`、`group_member/services.py` 的 `_audit`（目标名与操作人快照）。
