# Orange 项目指南

## 项目概述

**单 FastAPI app + 多模块**的平台。当前业务模块：**iam**（Identity and Access Management）；**monitor**（审计日志，后续接应用日志）已接入骨架与 audit_log 直写。
多 app（一个进程挂多个 FastAPI 实例）的场景另起项目，不并入本仓库。

架构底色是**六边形（ports/adapters）+ 分层**；DDD 按模块分级使用（默认轻量），iam 是学习载体。

**仓库结构**：`app/`（后端，本文件详述）+ `web/`（前端 React 管理台，约定见 **`web/CLAUDE.md`**）。前后端同仓、单 git 仓。

## 非平台模块

独立模块仓（按功能拆分，开源 / 闭源均可）通过**目录链接**挂入 `app/<module>`、`web/src/features/<module>`（真身在平台仓之外，链接路径进 `.gitignore`）。在这些目录下工作时，**先读模块仓自己的 `CLAUDE.md`**（如 `../orange-tools/CLAUDE.md`），模块内部约定优先于本文件未覆盖的部分；平台通用约定仍然适用。依赖由 workspace 统一解析（uv `members` / pnpm `packages`），模块依赖需 `uv sync --all-packages` 才会安装。后端 workspace 成员按**链接路径**声明（如 `members = ["app/tools"]`），每个模块自带 `app/<module>/pyproject.toml`；仓库真实路径不进入平台配置。

**分仓原则**：原则上**一个模块一个仓**，便于版本、发布、权限独立管理；也支持一个仓承载多个模块，但每个模块仍需独立维护 app/web 版本（N 个模块 = 2N 套发布），仓级 tag 与发布说明要写清包含的模块。**平台不感知仓库**：接入、权限、路由、模型都按模块名/链接路径管理，仓名不进入平台配置。

## 技术栈

- Python 3.13+ / 包管理 `uv`
- FastAPI（lifespan + 全局异常处理）；`app:create_app` 工厂 + uvicorn `factory=True`
- pydantic / pydantic-settings（分节 YAML（`core` / `iam`）+ `.env`，`YamlConfigSettingsSource`）
- Tortoise-ORM（`asyncpg` 驱动）+ **aerich**（迁移）；**tzdata**（Windows 无系统时区库）
- loguru（异步日志，分级输出）；future-uuid（UUIDv7）；bcrypt（密码哈希）；pyjwt + redis（令牌 = JWT + Redis 白名单）

## 项目结构

```
app/                               # 后端（本文件详述）；仓库根另含 web/（前端）、run.py、scripts/、pyproject.toml、config_example.yaml、CLAUDE.md
├── __init__.py                    # FastAPI 应用工厂 create_app() + lifespan（按 core.modules 动态挂载各模块 router）
├── core/                          # 全局共享基础设施（无业务语义）
│   ├── __init__.py                #   init_logger() / get_event_bus() / get_log_archive_controller() / trigger_log_archive() / start()（含模块 bootstrap 编排）/ stop()
│   ├── domain/                    #   DDD 领域抽象
│   │   ├── entities.py            #     AuditableEntity[IdType]（含软删除字段）
│   │   ├── events.py              #     BaseEvent / EventDeliveryEnum
│   │   ├── event_bus.py           #     EventBus / EventHandler / EventTransport
│   │   ├── event_outbox.py        #     EventOutboxStore 端口 / OutboxMessage
│   │   ├── repositories.py        #     BaseRepository：get/create/bulk_create/update/hard_delete
│   │   ├── units_of_work.py       #     TransactionContext / InTransactionType
│   │   └── value_objects.py       #     SingleValueObject（RootModel）/ BaseEntityId（root: uuid.UUID + value/new()）/ EventId
│   ├── application/               #   core 的应用层数据
│   │   └── dto.py                 #     RequestMeta（请求级技术元数据：request_id / ip / user_agent）
│   ├── infrastructure/
│   │   ├── settings.py            #     AppBaseSettings / CoreSettings / CORE_SETTINGS（含 persistence / cache / object_storage / authz / events / logs 段）
│   │   ├── event_bus_impl.py      #     EventBusImpl（best-effort 派发 + outbox 路由）
│   │   ├── event_relay.py         #     EventRelay / LocalEventTransport（outbox → transport）
│   │   ├── background.py          #     进程内后台任务门面（register / start_all / stop_all）
│   │   ├── log_archive/           #     日志冷归档（LogSinkPort / worker / keys / object_storage sink）
│   │   ├── persistence/           #     持久化（后端中立门面 + 具体后端）
│   │   │   ├── __init__.py        #       start/stop_persistence、run_persistence_migrations、get_in_transaction
│   │   │   └── tortoise/          #     ORM 后端
│   │   │       ├── tortoise_backend.py  # init / close / run_migrations + TortoiseTransactionContext
│   │   │       ├── models.py            # AuditableModel（ORM 审计基类，abstract）
│   │   │       └── postgres/postgres_backend.py  # DB 方言层（{backend}/）：build_connection 补 engine
│   │   ├── cache/                 #     缓存（与 persistence 同构的门面：cache/{backend}/{backend}_backend）
│   │   │   ├── __init__.py        #       start_cache / stop_cache / get_cache / get_cache_provider
│   │   │   └── redis/redis_backend.py
│   │   └── authz/                 #     授权引擎门面（命名连接 + 生命周期；spicedb 后端，只提供客户端）
│   │       ├── __init__.py        #       start_authz / stop_authz / get_authz_client / get_authz_provider
│   │       └── spicedb/spicedb_backend.py
│   ├── exceptions.py              #     异常两根 + ErrorKindEnum（纯定义，不依赖 fastapi）
│   ├── utils/                     #     schemas(PageResult) / validators / type_utils / jwt_util / password_hash
│   └── interface/                 #     接口层（core 自己的 HTTP 边界）——与业务模块的 {模块}/interface/ 同构
│       └── http/                  #   exception_handlers.py（异常→HTTP）/ dependencies.py（get_request_meta）
├── iam/                           # 身份与访问管理模块
│   ├── __init__.py                #   DB_CONNECTION = 'default'（本模块用的逻辑连接名，core 按约定读）
│   ├── bootstrap.py               #   模块启动钩子：超管种子 + 资源/权限目录注册 + 订阅 CurrentUser 快照失效（core 按约定调用）
│   ├── domain/
│   │   ├── shared/                #     enums.py / value_objects.py / exceptions.py / services.py（DataScopeService）
│   │   ├── user/                  #     entities.py / enums.py / repositories.py / services.py / exceptions.py / events.py
│   │   ├── role/                  #     entities.py / enums.py / repositories.py / services.py / exceptions.py / events.py
│   │   ├── dept/                  #     entities.py / repositories.py / services.py / exceptions.py / events.py
│   │   ├── resource/              #     entities.py（Resource 聚合根 + 内嵌 Permission 实体）/ repositories.py / enums.py / exceptions.py / events.py
│   │   ├── user_role_assignment/  #     entities.py / repositories.py / events.py
│   │   ├── login_log/             #     entities.py
│   │   ├── preference/            #     entities.py / repositories.py / exceptions.py（用户纯呈现偏好哑 KV）
│   │   └── current_user/          #     entities.py（CurrentUser.has_permission / data_scope_spec）/ repositories.py（当前用户缓存）
│   ├── application/
│   │   ├── common/               #     decorators.py / exceptions.py / dto.py / queries.py / services.py / ports.py（审计写入端口）
│   │   ├── current_user/          #     dto.py / services.py（CurrentUserApplicationService）/ ports.py（SessionManagerPort）/ event_handlers.py（快照失效订阅）
│   │   ├── preference/            #     dto.py / services.py（UserPreferenceApplicationService）
│   │   ├── user/                  #     dto.py / services.py（UserApplicationService）/ exceptions.py
│   │   ├── dept/                  #     dto.py / services.py（DeptApplicationService）/ exceptions.py
│   │   ├── resource/              #     dto.py / services.py（ResourceApplicationService）/ exceptions.py
│   │   ├── role/                  #     dto.py / services.py（RoleApplicationService）/ exceptions.py
│   │   └── user_role_assignment/  #     services.py
│   ├── infrastructure/
│   │   ├── settings.py            #   IAMSettings / JWTConfig / CurrentUserConfig / IAM_SETTINGS
│   │   ├── adapters/              #   端口实现：session_manager_adapter.py（JWT + Redis 会话白名单）/ avatar_storage_adapter.py（对象存储）/ audit_log_writer_adapter.py（审计防腐）
│   │   ├── cache/                 #   current_user_repo.py（CurrentUserRepositoryRedisImpl）
│   │   └── persistence/tortoise/{backend}/  # 按方言分目录（后端解耦）
│   │       ├── models/            #     __init__.py / user.py / dept.py / ...（每实体一文件）
│   │       ├── repositories/      #     __init__.py / user.py / ...（聚合仓储，含 领域↔表 映射）
│   │       └── queries/           #     effective_permission.py / dept_affected_users.py / permission_exists.py（CQRS 读侧查询）
│   └── interface/
│       ├── dependences.py         #   组合根：get_*（http / bootstrap / python api 共用）
│       ├── python/                #   对外 Python API（其他模块只经此调用）；按能力分包：{api}/{schemas,api}.py（如 auth/、resource/、user/）
│       └── http/
│           ├── router.py          #     模块路由汇总（用户侧 + 管理侧 admin_router）
│           ├── dependencies.py    #     get_current_user（Bearer → CurrentUser，只做身份提取）
│           ├── user/              #     api.py（user_router / admin_user_router）/ schemas.py
│           ├── dept/              #     api.py（dept_router / admin_dept_router）/ schemas.py
│           ├── role/              #     api.py（admin_role_router）/ schemas.py
│           ├── resource/          #     api.py（admin_resource_router / admin_permission_router）/ schemas.py
│           ├── preference/        #     api.py（self_preference_router，/users/me/preferences）/ schemas.py
│           └── session/           #     api.py（admin_session_router）/ schemas.py
├── monitor/                       # 监控与审计模块
│   ├── __init__.py                #   DB_CONNECTION = 'default'
│   ├── bootstrap.py               #   资源目录注册
│   ├── domain/audit_log/          #   AuditLog 实体 / 仓储接口 / 枚举
│   ├── application/audit_log/     #   AuditLogIn / GetAuditLogsIn / AuditLogOut / AuditLogApplicationService
│   ├── application/app_log/       #   GetAppLogsIn / AppLogFileOut / AppLogApplicationService / ports
│   ├── application/common/        #   dto（本地 CurrentUser）/ enums / exceptions / decorators / ports（AuthenticationPort）
│   ├── infrastructure/
│   │   ├── adapters/              #   authentication / app_log_store / app_log_tail / app_log_trigger
│   │   └── persistence/tortoise/{backend}/  # models（audit_log）/ repositories
│   └── interface/
│       ├── dependences.py         #   组合根
│       ├── python/audit_log/      #   公开写入口：schemas.py（AuditLogReq）/ api.py（write_audit_log）
│       └── http/                  #   health + audit_log + app_log（列表/查看/下载/tail/archive）；dependencies.py（Bearer → 本地 current_user）
```

## 架构规范

- **层依赖方向**：`interface → application → domain`；`infrastructure → application（仅 ports / queries 及端口契约类型：DTO / 枚举 / 异常）/ domain`——基础设施实现应用层/领域层定义的端口与查询接口（依赖倒置），应用层/领域层不反向依赖基础设施。`core` 不依赖任何业务模块；**模块依赖 core 时同样遵循这个方向**（只能依赖同层或更内层的 core，不能越层；`app.core` 顶层是基础设施门面，只有模块 `infrastructure` / `bootstrap` 可 import）。
- **配置分层**：配置在边缘加载、值流入内层；**`domain` / `application` 不 import settings**，组合根（`interface/dependences.py`）是唯一读取配置单例并完成装配的地方。落点：基础设施配置（连接串 / 密钥 / 桶名）留 infrastructure；应用策略（TTL / 上传上限 / 分页上限）由组合根注入标量，或放 `application/common/config.py` 的 frozen 配置模型；领域可配置规则（如密码长度）在 domain 定义 frozen 策略 / 值对象，由组合根映射后注入。真正的领域不变式仍硬编码在实体，不把配置当万能开关。
- **配置**：分节 YAML（`core` / `iam`）+ `.env`；优先级 **`init > env > dotenv > yaml > secret`**（env 高于文件，容器里可用环境变量覆盖）。
  - `core` 段：`app_name`、`debug`、`host`/`port`、`logs`（目录 / 轮转 / 保留 / 冷归档）、**`modules`**（启用模块清单）、`persistence` / `cache` / `object_storage`
  - **连接配置（平台规约）**：基础设施统一为 `connections: {连接名: {backend, ...}}`——连接名是 dev 与 ops 的契约（**名字跨环境不变，backend 与凭据/参数随环境变**）。
    - `persistence` 另有一个**全局** `orm`（ORM 框架）：模型注册表 / aerich 迁移账本 / 事务上下文都只有一份，**一个进程只能有一个 ORM**；连接只声明各自的引擎 `backend`（原 `dialect`）。
    - `cache` / `object_storage` / `authz` 没有全局 backend——**每个连接自带 backend**，同一部署内不同连接可用不同实现（前提是消费模块为该 backend 提供了 adapter；provider 缺省等于 backend）。
    - `authz` 当前只有 `spicedb`（gRPC，v1.57.1）；core 只做连接/客户端/生命周期与启动探活（`ReadSchema`，空 schema 的 `NOT_FOUND` 视为正常），**不含授权语义**——group 的 schema / 关系 / `can` / `list_allowed` 归 collaboration，模块经 collaboration 公开 API 使用，不直连引擎。
    - **group 授权事实在 DB，引擎是派生索引**：写用例在 DB 事务内只写事实 + at-least-once 领域事件（`collaboration_event_outbox`），由 `EventRelay` 提交后写引擎；投影 handler 按当前 DB 事实重放（幂等、可乱序）。**不要在业务事务内直接写引擎**（引擎与 DB 无法同事务，写得早会造成引擎领先 DB）。
    - **模块只选择连接名，不自带连接定义与凭据**：DB 用模块 `__init__.py` 的 `DB_CONNECTION`，缓存/对象存储用模块配置里的 `connection:`。core 未提供的 kind（向量库、消息队列等）才允许模块在自己的 settings 里自带连接配置。
    - **模块侧 adapter 装配（标准范式）**：组合根按连接的 `provider`（同 backend 内的厂商差异）→ 专用 adapter、`backend` → 通用兜底，**都未命中即启动装配期 fail-fast**；client 由 core 注入，桶名 / key 布局 / 错误码映射等业务语义归模块 adapter。
    - **模块 adapter 先单文件收口**（如 `avatar_storage_adapter.py`、`artifact_storage_adapter.py`），实现或厂商变多、文件拥挤时再按 backend 拆目录；不要为「可能的第二种实现」预建层级。
    - core 启动时按 backend 分组、**一次性初始化并统一持有全部 client**（任一连接失败即启动失败）；模块引用的名字不存在 → 装配时 fail-fast。
- 实体与值对象统一用 pydantic：实体 `BaseModel`；值对象 `frozen=True`（校验用 `model_validator` / `field_validator`，脱敏等用 property）。**应用层 DTO 用普通 `BaseModel`，不加 `frozen`**（不可变/可哈希是值对象语义，DTO 不承担）。**项目内不用 dataclass 作为 DTO/值对象**。
- **值对象序列化（pydantic）**：单值 VO 继承 `SingleValueObject[value]`（`core/domain/value_objects.py`，基于 `RootModel`）——**出入裸值**（校验接受 裸值 / 同类型实例；嵌套序列化同为裸值），OpenAPI 展示为 `string`（`BaseEntityId` 带 `format: uuid`）。**构造传裸值**（如 `UserId(uuid)`），**读取用 `.value`**（领域访问器；`.root` 是 RootModel 实现细节，仅供值对象自身实现内部使用，外部调用端不用）。**多字段（结构化）VO 不套它**（如 `RoleSummary` / `DataScopeSpec`），用 frozen `BaseModel` 按对象序列化。
- **实体 ID**：`BaseEntityId`（持有 `uuid.UUID`）及其子类 `UserId`/`RoleId`/`DeptId`/`UserRoleId`/`ResourceId`/`PermissionId`/`EventId`；用 `XxxId.new()` 生成（UUIDv7）。**不设 IdProvider 端口**。
- `AuditableEntity[IdType]` 泛型审计基类（created/updated/deleted 的 at/by；`is_deleted` 是 `deleted_at` 的派生属性，不落库）。
- 仓储继承 `BaseRepository`：`get / create / bulk_create / update / hard_delete`。**删除选择收敛在仓储边界**：`get(id, include_deleted=False)` 与列表/过滤方法默认不返回已删对象（SQL 层过滤）；要看已删必须显式 `include_deleted=True` / `deleted=True`，应用层不做二次过滤。
- **删除语义统一**：`delete` = **软删**（实体方法，只写 `deleted_at/by`；**删除与业务状态正交**——`status` 只表可用性（`ACTIVE`/`DISABLED`），删除判别一律看 `deleted_at`，实体上 `is_deleted` 是派生属性）；`hard_delete` = **物理删**（仓储），悬空引用由**应用层**在同一事务内级联清理；`evict` = 缓存淘汰。**裸 `delete` 绝不表示物理删除。**
- **列表读约定**：读接口**默认只返回未删**（`deleted_at is null`）；回收站走**显式 `?deleted=true`**（只看已删）。仓储统一为 `get_all(status: StatusEnum | None = None, deleted: bool = False)`；`status` 只筛业务状态。**派生视图**（如 catalog）不受此约定约束——按用途只给可用项，且**停用（`DISABLED`）≠ 删除**、照常列出。
- **列表审计（iam）**：列表/详情响应带生命周期时间（属于数据 DTO）+ 操作人快照（`AuditOut` 嵌套 `{id, username, nickname}`；硬删操作人名字为 null 但 id 仍在）。列表用 `AuditService.build_many` 批量装配，避免 N+1。
- **回收站（iam）**：软删对象恢复走 `POST /{id}/restore`（`*:admin_restore`）；彻底删除走 `DELETE /{id}/hard-delete`（`*:admin_hard_delete`，仅限已删，应用层级联清悬空引用）。部门恢复父删则拒、祖先非全活跃则自身落 `DISABLED`；部门彻底删除级联整棵已删子树。**资源删除只级联软删当时仍存活的权限**（已单独删的保留原删除时间）；**恢复只复活随资源一起删的那批**，单独删的权限留在权限回收站。权限彻底删除前先清角色引用。
- **批量删除（iam）**：用户 / 角色支持批量：`DELETE /api/iam/admin/{users|roles}`（body `{user_ids|role_ids}`，软删）、`DELETE .../hard-delete`（硬删）、`POST .../restore`（恢复）。**单事务 all-or-nothing**；软删 / 恢复各写 **1 条聚合审计**，硬删写**逐对象完整快照**；批量软删 / 硬删失败写 **1 条批次级失败审计**（rollback 后另开事务）；事件逐对象；**批量不限量**（后端自动分拆为后续优化）。单条接口保留并委托批量 use case；移动端暂未接入多选。
- **启用 / 停用（iam）**：统一 `PUT /api/iam/admin/{users|roles|depts}/{id}/status`（body `{status}`，复用各自 `*:admin_update`），与更新接口共用同一应用层状态变更逻辑（部门仍走 `_cascade_status` 级联）。**超管不能停用自己**（否则可能失去唯一能恢复系统的账号）。
- 枚举统一 `str, Enum` 且以 `Enum` 结尾（`StatusEnum`、`UserTypeEnum`、`DataScopeEnum`）。
- **异常与响应**：两条根（`core.exceptions`：`InfrastructureBaseException` 技术中立 / `BusinessBaseException` 业务合一）+ 统一错误体 `{code,message,details}`；HTTP 映射见 `app/core/interface/http/exception_handlers.py`。详见「异常与 HTTP 响应」。
- `PageResult[DataType]`（`core/utils/schemas.py`）；`check_unique`（`core/utils/validators.py`）。
- interface/schemas 可直接引用 domain 值对象作字段类型（pydantic 自动校验/序列化，裸值出入）。
- **请求元数据**：`RequestMeta`（`request_id` / `ip` / `user_agent`）在 `core/application/dto.py`；由 `core/interface/http/dependencies.py::get_request_meta` 从请求构造，**显式传给写用例**（不用中间件/ContextVar），不进 `CurrentUser` / 缓存。写用例签名为 `request_meta: RequestMeta | None = None`——`None` 表示非请求上下文（python api / 后台任务），HTTP 边界必传；审计**记录的组装**（操作人快照 + 请求元数据 + monitor DTO 映射）在 infrastructure adapter，port 只接收调用方上下文与业务事件字段。
- 应用服务接 DTO（`CreateUserIn` 等）并调用领域服务完成业务逻辑。
- **事务**：`TransactionContext` + `InTransactionType`（DI）；实现由持久化后端提供，经 `core.infrastructure.persistence.get_in_transaction(模块)` 取用——**组合根按模块绑定 `DB_CONNECTION`**（多连接时事务与 outbox 落在同一连接）；应用层 `async with in_transaction():`（tortoise 事务连接按 task ContextVar 自动绑定）。
- **领域事件**：`EventBus` / `EventHandler` / `EventTransport` 抽象，`BaseEvent` 在 `core/domain/events.py`。事件按**投递保证**分两类：`best_effort`（默认、可丢，进程内后台派发，如 `UserChanged` 清快照）与 `at_least_once`（不可丢，写生产模块的 `*_event_outbox`，由 `EventRelay` 轮询取事件、经 transport 投递，如 `UserHardDeleted`）。**事件类按聚合归属放各子域 `domain/*/events.py`**；**订阅者（副作用）放应用层**。可靠事件的 outbox 必须与业务写在**同一事务**内；模块在 `bootstrap` 用 `persistence.get_event_outbox_store(<模块模型>)` 登记，表模型继承 core 的 `EventOutboxModel`（表随模块迁移）。Relay 现在只挂 `LocalEventTransport`；webhook / broker 作为新的 `EventTransport` 加入即可，生产/消费代码不变。**一条 outbox 行会投递给所有 transport；部分失败重试会对已成功的 transport 重复投递，因此消费方必须幂等（按 `event.id` 去重）**。`LISTEN/NOTIFY` 只能当唤醒信号，轮询是底线。资源/权限的状态、软删、恢复、硬删都会改变有效权限，故发 `ResourceChanged` 清快照。**跨模块订阅**：由生产方在 `interface/python` 暴露注册钩子（如 iam 的 `register_user_hard_deleted_listener`，回调收裸 UUID，`UserHardDeleted` 为 `(user_id, operator_id)`），消费方在 `bootstrap` 订阅——事件类型与值对象不跨模块；`UserHardDeleted` 只在物理删除时发（软删/恢复只发 `UserChanged`），供其他模块清理属于该用户的数据。**outbox 清理**：core 的后台任务按**行数上限**裁剪各模块 outbox 的 DONE 行（`core.events.outbox_done_max_rows`，每表默认 10 万，`0` 关闭；`processed_at` 最旧优先、分批删），**DEAD 行不自动删**（故障现场，留给死信工具）。outbox 表有 `(status, next_attempt_at)` / `(status, processed_at)` 索引；模块自定义 outbox 模型时 `Meta` 须继承 `EventOutboxModel.Meta` 并显式 `abstract = False`，否则丢索引 / 不建表。
- **后台任务（自主驱动 × 同进程）**：core 提供 `core.infrastructure.background` 门面（`register` / `start_all` / `stop_all`，任务契约 `start()` / `stop()`）；模块在 `bootstrap` 注册，core 在模块钩子之后统一启动、关闭时逆序停止（在释放对象存储之前）。只放**没有事件可等、自己按时间/状态轮询、轻量 IO、幂等可自愈**的常驻任务（如日志冷归档）；有事件等待走事件总线，重任务/需持久化/需扩缩容走独立 worker——门面不提供消息消费、队列、持久化、cron。多 worker/多副本会各跑一份，需幂等或锁。**手动触发**是命令不是事件：唤醒任务的 `trigger()`（如 `asyncio.Event`），不发事件。
- **持久化（后端中立）**：只有 `infrastructure/persistence/` 内允许 import 具体 ORM；core 只通过门面访问。
  - 抽象层：`core/infrastructure/persistence/__init__.py`（`start/stop_persistence`、`get_in_transaction`）
  - 具体后端：`core/infrastructure/persistence/{orm}/{orm}_backend.py`
  - DB 方言：`core/infrastructure/persistence/{orm}/{backend}/{backend}_backend.py`（由**连接声明的 `backend`** 选；把连接拼成 ORM 认的连接，补 `engine`）——**不同连接可用不同引擎**
  - **每模块连接**：模块在自己 `__init__.py` 声明 `DB_CONNECTION`；**缺失或为 `None` 表示该模块不用持久化**（跳过 Tortoise app / 迁移，不要求模型路径）；声明了连接名则 core 读取作该模块 app 的 `default_connection`；连接名→物理库由 config 的 `persistence.connections` 绑定（**连接名 = dev 与 ops 的契约**）
  - **模块基础设施按方言分目录**：`app.{模块}.infrastructure.persistence.{orm}.{backend}/{models,repositories,queries}`；`{backend}` 由该模块连接的 `backend` 决定（**models/queries/repositories 都按方言拆开**）。模型须在 `{backend}/models/__init__.py` 汇总导出（否则 Tortoise 发现不到）
  - 组合根取方言实现：`core.infrastructure.persistence.module_infra(模块, 子模块)`（按模块的连接解析 backend、动态导入）；组合根**不硬编码方言**
  - 迁移：aerich，`migrations/` **不入库**（版本账本在数据库 `aerich` 表）；`auto_migrate` 控制启动期是否迁移。按模块逐个 app 执行时须清空 aerich 的**类级** `Migrate.upgrade_operators/downgrade_operators`——它们不会随 `Command` 重置，否则上一个模块的 DDL 会被写进下一个模块的迁移
- **模块 bootstrap**：`core.start()` 按 `core.modules` 动态 import `app.{模块}.bootstrap` 并调用其 `bootstrap()`（钩子可选）。core 只认约定，不认识具体模块。
  - **资源/权限目录声明固定放各模块自己的 `bootstrap.py`**（如 `IAM_RESOURCE_DECLARATIONS`），启动时幂等注册；不塞进包 `__init__`，也不散落在子包里。
  - **对账 pass**：注册后，本模块中**已无代码声明**的 `SYSTEM` 资源/权限自动**软删**并告警；软删保留 id，声明重新出现时复活同一行、角色授权自动恢复。`CUSTOM` 条目一律不碰。对账只软删；后台可手动硬删 `CUSTOM` 或**已软删的 `SYSTEM` 墓碑**（清理对账残留，重新声明会创建新 id）。
- **路由挂载**：core 不认模块。app 工厂按 `core.modules` 动态 import `app.{模块}.interface.http.router`（暴露 `router`）并 `include_router(prefix=f'{API_PREFIX}/{模块}')`（`API_PREFIX='/api'`，与前端路由/静态资源分离；**URL 版本 `/v1` 暂不做**，需要时只改该常量，不在 interface 层加版本目录）；模块未提供则跳过（判 `ModuleNotFoundError.name == path`，路由内部有真错则炸）。**每模块一个 `router`**（用户侧 `<resource>_router`；管理侧聚合到 `admin_router`，资源 router 命名 `admin_<resource>_router`），resource 路由本体放 `interface/http/{resource}/api.py`。
- **组合根**：`app/{模块}/interface/dependences.py` 提供 `get_*`，由 http（FastAPI `Depends`）、bootstrap、python api 共用。
- **抽象取舍判据**：Port 只在「**触碰外部（IO/第三方）**」或「**测试要替换**」时才抽；纯计算/纯数据**不抽**（直接函数/值对象）。
- **包 `__init__` 不放重副作用、也不放会拖入其它层的 import**（判据是"导入的耦合/成本"，非"有无副作用"）：模块启动钩子（有副作用）独立成 `bootstrap.py`；依赖其它层类型的声明（如资源目录，依赖 application DTO）也放 `bootstrap.py`（否则 `import app.{模块}.domain.*` 会连带拖入 application/循环导入）；**纯常量**（如 `DB_CONNECTION`，零依赖零副作用）可放 `__init__`。FastAPI app 用工厂而非模块级实例。
- **领域规则收口在实体**（防漂移）：如 `User` 的 nickname 缺省=username、非超管不得使用保留用户名（`admin`）；`Dept.move_under` 的环路校验。
- **资源/权限目录（iam RBAC）**：资源=名词（`module` 分组、扁平无层级），权限=资源×操作；权限标识 `module:resource:action`（如 `iam:user:admin_create`），完整 key 运行时派生、不落库；`(module,code)` 与 `(resource_id,action)` 唯一。**`Resource` 是聚合根，`Permission` 是其聚合内实体**（身份从属资源）——`ResourceRepository` 整体装配/保存（**读路径默认只装配未删权限；声明/写路径显式含软删行**以保 action 身份、按 id upsert 不删重建）；`Resource.delete` 级联软删其权限。两者各有 `resource_type` / `permission_type`（`SourceTypeEnum`：`SYSTEM` 代码声明 / `CUSTOM` 后台自建），供「对账」区分代码拥有与后建。**后台管理**：`/api/iam/admin/resources`（列表/新建/更新/状态/软删/恢复/硬删）与 `/api/iam/admin/permissions`（扁平列表/新建/更新/状态/软删/恢复/硬删）；列表含审计，资源列表含聚合内权限。**`SYSTEM` 条目后台只读**（可编辑字段、状态、软删、恢复均拒绝），但**已软删的 `SYSTEM` 墓碑允许彻底删除**（清理对账残留；重新声明会创建新 id、原角色授权不自动恢复），且允许在其下新增 `CUSTOM` 权限；`CUSTOM` 条目可管理。**权限回收站** = `GET /api/iam/admin/permissions?deleted=true`：只列**资源仍存活**的已删权限（随资源删的跟着资源走，不单独出现）；资源恢复只复活随资源一起删的权限。
- **角色（iam）**：`code` 为唯一标识（不可改），`name` 仅作昵称。角色聚合跨三表：`iam_role` + 关系表 `iam_role_permission` / `iam_role_dept`（**裸映射：无 status/审计，移除即物理删**）。**聚合根 `Role` 持有 `permission_ids` / `custom_dept_ids`（其他聚合的 id 引用，非对象）**（`permission_ids` 引的是 Resource 聚合**内嵌实体**的 id——此处「跨聚合只引根 id」让位于「权限身份从属资源」），由 `RoleRepository` 整体装配/保存（`get`/`get_all` 连带集合，`create`/`update` 连带落库，关系做差集替换）；**跨聚合不级联**（**状态层面**：软删 / 禁用等状态变更不级联改其他聚合，一致性靠读路径按「未删 ∧ ACTIVE」过滤；**物理硬删**则显式级联清理从属行——无 FK，应用层做）。此约定的前提是「状态不级联**不影响业务判断**」，若日后发现有影响，软删也需级联（**待观察**）。`user_role` 才是实体（因需用户自助 DISABLED 某条授权；时限也挂它），**一行/状态翻转：`UNIQUE(user_id, role_id)`，重加曾移除的角色复活（清 `deleted_at`）已有行、不新插**。
- **部门（iam）**：部门树用**物化路径** `ancestors uuid[]`（根→父的祖先 id、不含自己）+ GIN 索引（Tortoise `contrib.postgres` 的 `ArrayField` / `GinIndex`）——找子孙走 `ancestors__contains`（`@>`）单查询。**移动**在应用层事务内连带重写子孙 `ancestors`，实体 `move_under` 做**环路校验**、`shift_descendant_ancestors` 重算子孙路径。**删除 = 级联软删整棵子树**（不允许「只删父、留子」，维持不变式「父已删 ⇒ 子必删」），子树内任一部门下有用户则整体拒绝。**状态级联**（不变式「子 ACTIVE ⇒ 祖先全 ACTIVE」）：停用 → **未删**子树全部 DISABLED；启用 → 祖先链中非 ACTIVE 者一并 ACTIVE（只校验**真正会被修改**的祖先的可写权限，防向上越权）；恢复时若自身 ACTIVE 但祖先非全活跃 → **自身落 DISABLED**（不惊动祖先）。已删子树保留删除前状态；状态变化不影响数据范围（解析不看 status），故不发结构事件。同级同名唯一：应用层校验 + DB `(parent_id,name)` 唯一索引兜底（**根部门 `parent_id` 为 NULL，DB 拦不住，靠应用层**）；且**软删仍占位**（唯一性检查显式 `include_deleted=True`），故恢复时不会撞名。结构变更（增/移/删）或部门重命名提交后发 `DeptStructureChanged`（携带受影响部门 = 旧/新父祖先链的对称差；**移动时另含被移动部门及其子树**，因快照里的部门祖先链需要重建；**重命名时含该部门自身**，因 dept.name 进了快照），供快照失效**精确定位**。**部门选择器**统一走 `GET /api/iam/depts/visible`（登录即可、按 `data_scope_spec` 过滤的精简 `id/name/parent_id` 树；SELF 为空），不要求管理码；管理页的 `GET /api/iam/admin/depts/tree` 要求 `iam:dept:admin_read`。
- **审计日志（monitor）**：`monitor_audit_log` **只追加**（无更新/软删）；动作码 `module:resource:action`，`resource` 是**聚合根码**（user / role / dept / resource / user_role / current_user），`target_type/target_id` 是具体对象；`auth_method` 记**单次认证来源**（登录事件 password/oauth，业务动作 session/api_key，API Key 另带 `api_key_id`），会话最初登录方式属于会话元数据、不重复到每条动作；`summary` 人类可读，失败用 `error_code`（必填）+ `error_message`；`occurred_at` 业务发生时间，`persisted_at` 落库时间。写入经公开 Python API `write_audit_log` **在调用方业务事务内直接写 `audit_log`**（同库原子）；将来审计分库/接消息中间件时，由**生产方** outbox + relay 投递，monitor 作为消费方幂等落库（消费方不建 outbox）。查询：`GET /api/monitor/audit-logs`（权限 `monitor:audit_log:read`，支持 module/resource/action/operator(id/username)/target/result/keyword/时间范围过滤 + 分页）。**审计与否按行为危险性决定，不按成败**：高危动作（硬删、批量删除）成功与失败都审计；低危写失败走访问日志。iam 的 user / role / dept / resource（含 permission）/ user_role 普通写用例记成功；批量软删 / 硬删失败已接入批次级失败审计（rollback 后另开事务）。登录成功/失败事件已接入（成功 fail-closed、失败 best-effort），登出/会话事件未接。
- **应用日志（monitor）**：core 负责 loguru 写入（`rotation` / `retention`）与冷归档（`LogArchiveWorker` → 对象存储专用 `orange-logs` 桶，key `{instance}/{yyyy}/{MM}/{dd}/{文件名}`，`core.logs.archive.enabled` 控制）；monitor 只做读侧：`GET /api/monitor/app-logs`（列表，`monitor:app_log:read`）、`/view`、`/download`、`/tail`（SSE，只读活跃 `app.log` / `error.log`）、`POST /archive`（`monitor:app_log:archive`，唤醒 core 任务，未启用 409）。**不做解析 / 检索 / 索引表**；要查日志请下载后本地处理。
- **会话 / CurrentUser（iam）**：会话由 `SessionManagerPort` 管理——JWT（自包含 `exp` + `jti`）+ Redis **会话白名单** `iam:user_sessions:{uid}`（hash：`session_id`（即 JWT `jti`）→元数据，**HEXPIRE** 每 field 独立 TTL）；服务端不保存 bearer token 本身；多端=多 field，单端按 `session_id` HDEL、全端 DEL；业务层只使用 `session_id`，`jti` 只存在于适配器/JWT。会话元数据含 `login_at` / `expires_at` / `login_ip` / `login_user_agent` / `login_method`（password/oauth，旧会话按 password 兜底）；`authenticate` 只校验 JWT 与白名单存在，不读元数据。在线会话：`GET /api/iam/admin/sessions`、`DELETE /api/iam/admin/sessions/{user_id}`（body `{session_ids}`）、`DELETE /api/iam/admin/sessions`（body `{user_ids}`，多个用户全部会话）；权限 `iam:current_user:admin_read_sessions` / `admin_revoke_sessions` / `admin_revoke_users`；列表用户名快照优先、用户表回退；踢下线审计 best-effort。CurrentUser **快照** `iam:current_user:{uid}`（`snapshot_ttl_seconds` 缺省 = 令牌期）：含 `roles` / `permission_codes` / `data_scope_spec` / `dept`（部门快照：id/name/ancestors）；**变更只清快照、会话不掉线**，快照缺失或结构不兼容（解析失败）则重解析回填。有效权限由 `EffectivePermissionQuery.resolve`、数据范围由 `DataScopeService.resolve` 解析（均**应用层 common / domain 共享**，非聚合仓储）；快照失效由领域事件驱动（`application/current_user/event_handlers.py`）。Redis 由 **core 门面** 管理（`core.cache.connections` 命名连接，同 persistence；未配置则不启动）。**已知瓶颈**：在线会话列表是 `SCAN` 全量 + 逐用户串行读取，无分页/筛选，成本随在线用户数线性增长；规模阈值与分阶段演进见本地待办清单。
- **认证 / 授权（iam，双入口）**：**身份提取在接口层**（`interface/http/dependencies.py::get_current_user`，`Authorization: Bearer` → CurrentUser，缺/坏 → 401）；**授权判定是业务规则、收敛到 application**——功能权限 `current_user.has_permission(*groups)`（**逗号分隔的参数之间「或」、元组内「与」**（DNF）；超管旁路）、数据权限调 access service（`can_access`），**http 与 python api 两入口一致**。功能权限门禁可用 `@requires_permission(*groups)`（`application/common/decorators.py`，**同款与/或模型**；**空参定义期报错**；**按名绑定 `current_user` 参数**，缺参数亦定义期报错）；敏感账户操作（API Key / 会话管理）另加 `@requires_session`（只允许 `auth_method=session`，防泄露凭据自我续命）；数据权限随对象变、需查库，仍手动调。接口层只做 `kind→状态码` 映射（403），**不判权限**。API Key 的 scope 不授予 `iam:api_key:*`：授权校验与 scope 候选两侧共用同一过滤（管理接口强制会话，key 调用本就不可用）；安全边界靠 `@requires_session`，过滤只为语义一致。
- **数据权限（iam）**：数据范围在**快照构建时**解析成 `DataScopeSpec` 存进 `CurrentUser.data_scope_spec`（超管 → ALL；其余读「未删 ∧ ACTIVE」的 `user_role`→`role`，按「最宽松胜出、同模式并集」合并，`DEPT_AND_CHILD` 用部门树 `ancestors` 展开；无角色 / 仅 SELF → SELF）。读侧**直连** `current_user.data_scope_spec`（不再现场查库），仓储用 `scope_filter` 翻译成过滤条件。对象级判定走各 access service 的 `can_access`（`get_allowed_dept_ids` / `get_allowed_user_ids` / `get_allowed_role_ids`）。**角色不受数据范围管**；若要按部门管角色，需先有「数据可见性列」，未来再议。
- **管理侧 / 用户侧命名（2026-12-03）**：管理侧动作统一 `admin_*`、URL 统一 `/api/{module}/admin/*`；用户侧动作不加前缀（`read` / `search`）。`admin_*` 与前端放在哪个 workspace **正交**；**平台模块的管理页统一贡献到 `ADMIN_WORKSPACE`（`admin` 通道）**，非平台模块按自己的门面决定。`manage_*` 退役，tools 等后续迁移；**monitor 是已知例外**：只有管理侧、无用户侧，路由/码暂不加 `admin` 前缀（已在 `app/monitor/interface/http/router.py` 标注），若后续造成误导再统一。`iam:user:read` 是用户侧目录码；权限资源仍按 domain 定（会话管理用 `current_user`，`session` 只是 URL 投影）。权限的「侧」用显式 `PermissionSurfaceEnum`（`ADMIN` / `USER`，可空； **None = 未标注，不等于 USER**），**不从 action 字符串推导**；`surface` 只做目录展示，不参与授权。
- **用户偏好（iam，2026-12-29）**：`iam_user_preference` 哑 KV，一行 `(user_id, client, namespace, key) → JSON`（唯一键含 `client`，后端不枚举、仅按字符串分区）；只存用户显式改过的**纯呈现覆盖值**，未设置不写库，reset 物理删回默认；默认值 / schema / 解析失败回退归前端，后端不做业务判断、不记审计、不入 `CurrentUser` 快照。自助接口 `/api/iam/users/me/preferences`：`GET`（按 client/namespace 过滤列表）、`PUT`（单条 upsert，last-write-wins）、`DELETE`（按 client/namespace/key 过滤物理删；全空 = 清空；按 key 删必须带 namespace）。约束：单值 ≤ 4KB（UTF-8 紧凑 JSON）；**每用户保留容量 500 条（含所有 client，不是拒绝配额）**——新增 key 超限时同事务淘汰 `updated_at` 最旧条目（静默回默认，不返回 409），覆盖已有 key 不占容量；废弃 key 无需发布侧清理，随写入自然挤出，暂不做 TTL。**偏好是 best-effort 有界缓存，可能不告而别回默认**：不要存必须长期存在 / 参与业务判断的数据（业务设置 → 模块 typed 设置；收藏/历史 → 模块实体/行为数据）；key 粒度 = 一个逻辑偏好单元（value 可为对象），勿一页一个万能 key，也别过碎；schema 兼容演进靠前端 `parse` 回退，破坏性变更换 key/namespace。用户硬删同事务 `hard_delete_by_user` 清理。前端 hook `useUserPreference`（乐观更新 + 共享缓存）经 `@features/iam` 门面导出，约定 `client`：`web`（本端）/ `common`（跨端共享）。
- **用户侧内容可见性（模块自持，推荐模式）**：功能权限码决定「能否使用功能」，iam `data_scope` 决定**管理侧**行范围，模块自己的 `visibility` 决定**用户侧**「我创建的内容给谁看」；三轴正交，**不 OR 合并**。可见性是内容行属性，用独立枚举（参考 `self / dept / dept_and_child / public`），不复用 `DataScopeEnum`；部门类按内容创建时的部门快照判定，`dept_and_child` 依赖 iam 快照里的部门祖先链。用户侧读 = owner ∨ public ∨ 同部门 ∨ 创建部门为查看者祖先；写（改/执行/删）只认 owner。管理侧用独立端点/菜单/`admin_*` 权限码 + `data_scope`，仅交互式会话，治理写动作写审计。跨模块展示创建人/部门走 iam 公开批量 API（`get_user_refs` / `get_dept_refs`），按页批量解析，避免 N+1。参考实现见 `tools` 模块；详细约定见 `docs/visibility.md`。这是推荐模式，不是平台强制抽象。
- **协作组发现与加入（collaboration，2026-12-22）**：`Group` 两轴策略 `searchable`（是否出现在发现列表）与 `join_mode`（`DISABLED` / `APPROVAL` / `DIRECT`，默认 false + disabled 私有），**两轴正交**（可搜但暂不开放加入合法）；仅 owner 可改（owner-only capability `group_manage_access`，独立用例 `PUT /groups/{id}/access-policy`，不塞进 `update_group`）。发现走 DB-only 搜索 `GET /groups/discover?keyword=`（模糊 name/description；**空关键词 = 浏览全部可发现组（当前取舍，后续可能改为不输入不返回 / 推荐组）**），单组公开精简信息 `GET /groups/{id}/preview`（非成员仅 `searchable` 或 `join_mode != disabled` 可见，否则 404；`member_count` = 未删直接成员行 + user owner 隐式 1）。加入统一 `POST /groups/{id}/join`（幂等，返回 `joined / pending / already_member`）；`APPROVAL` 用 `collaboration_group_join_request`（`active_key` 唯一保证一人一组一条 pending，终态新行重申请），列表 / 审批嵌在组下 `GET/POST /groups/{id}/join-requests...`（`group_manage_members`，manager+），申请人 `.../cancel` 取消，我的申请 `GET /groups/join-requests/mine`。级联：解散 / 归档 / `join_mode→DISABLED` / 被直接添加 / 已是成员 / 用户彻底删除 → pending 置 `INVALIDATED`；归档拒绝加入；硬删级联删申请并进快照；恢复不回滚终态。`DIRECT` 加入与审批通过建 `MEMBER` 成员并走 `GroupMemberChanged` 投影；审计：直接加入 `group_member:join`，审批通过/拒绝/失效 `group_join_request:*`，申请/取消不审计。

### 命名约定

- **自定义 / 第三方依赖的抽象**：接口用 `XxxPort`（`ports.py`），实现用 `XxxAdapter`（`adapters/xxx_adapter.py`）——对应六边形 Port/Adapter。
- **DDD 原生抽象**（`Repository` / `EventBus` / `UnitOfWork`）：沿用 DDD 词汇命名接口，实现以 `XxxImpl` 结尾（如 `EventBusImpl`、`UserRepositoryTortoiseImpl`）。
- **纯计算工具**：直接放 `core/utils/`（函数或简单类，如 `password_hash`、`JWTUtil`），**不套 Port**。
- **数据类型的归属按语义定**（不按谁先用）：领域概念 → domain（entity / 值对象）；应用层通用数据（含查询结果）→ `dto.py`；端口私有契约类型 → 与端口同处 `ports.py`（过长时拆 `ports/` 包，一端口一文件）。
- **查询（CQRS 读侧）不与聚合仓储混放**：跨聚合只读查询放**应用层**（接口 `common/queries.py`，实现 `infrastructure/persistence/tortoise/queries/`）；`repositories/` 只留聚合仓储（entity ↔ 表）。
- 枚举统一 `XxxEnum`，且 `str, Enum`。
- **接口层 schema 命名**：接口层（HTTP 的 `schemas.py` 与 Python API 的 `interface/python`）用 `XxxReq`（入参）/ `XxxResp`（出参）；应用层 DTO 用 `XxxIn` / `XxxOut`。两套不混用。**Python API 的公开 schema 定义在 `interface/python/{api}/schemas.py`，当前用继承应用层 DTO 的空子类作为契约缝隙；不要直接 re-export 应用层 DTO。**

### 异常与 HTTP 响应

> 以下为**当前取舍**，随需求可变；调整时同步本节。

**两条根**（都在 `core/exceptions.py`，层中立、纯定义）：
- `InfrastructureBaseException`——**技术中立**。基础层负责「库异常 → 本族」，**跨边界禁止抛第三方库类型**。兜底就是根本身，某关切真实到要单独 catch 时才加子类。基础设施**不主动**包装库异常（默认让存储/缓存异常冒成 500、当 bug 处理），确有业务需要时才就地包。端口特有的中立异常继承本族、**放该 port 的 `ports.py`**（如 `SessionVerificationException`）。
- `BusinessBaseException`——**业务**。domain 与 application **合一**（不再分两棵）。类级 `code`（稳定机读码）+ 类级 `kind`（`ErrorKindEnum` 语义类别）+ 实例级可选 `details`。

**翻译职责**（不许混）：基础层做「库异常 → 中立」；应用层做「中立 → 业务」（**唯一**做这跳的地方；仅当它有业务含义时）。**基础设施层不许 import 业务异常**（端口接口例外，可 lint）。

**HTTP 映射**（`app/core/interface/http/exception_handlers.py`）：`kind →` VALIDATION/400、UNAUTHENTICATED/401、FORBIDDEN/403、NOT_FOUND/404、CONFLICT/409；技术/未捕获 → 500（不泄露内部、日志带堆栈）。归一 `RequestValidationError`（422）与 `HTTPException`。**统一错误体** `{code, message, details}`；**成功侧不套信封**，直接返数据、语义由 HTTP 状态码承担。

**异常归属**：具体业务异常按**语义**放各子域（`domain/*/exceptions.py`、`application/*/exceptions.py`）；模块业务根 `IAMBusinessBaseException` 在 `iam/domain/shared/exceptions.py`。

**异常 code 命名**：`<MODULE>_<业务概念>_<条件>`；只有模块级通用错误（认证 / 权限门禁等）允许 `<MODULE>_<条件>`。业务概念取**聚合根或稳定领域词**，不取目录名（`IAM_USER_AVATAR_INVALID` 而非 `IAM_AVATAR_INVALID`）。code 全局唯一、对模块外是稳定契约，发布后不随意改。

**跨模块（python api）**：模块的公开 Python API 统一放 **`interface/python/`**，其他模块只从 **infrastructure adapter** 调用它（application/domain 不 import 其他模块；基础设施依赖是可替换边缘，不是核心耦合）。公开入参/出参在 `interface/python/{api}/schemas.py` 定义 **`XxxReq` / `XxxResp`** 契约层，不直接暴露应用层 DTO。调用方 `except BusinessBaseException` + 按 `code` 区分；**模块根与异常类型不对外发布**。故 **`code` 须当稳定接口**（前缀命名空间、不随意改）。**受控例外**：模块 `bootstrap.py` 的资源/权限目录注册可直接调用 iam 的公开注册 API——iam 在此是权限注册中心，bootstrap 是专用初始化位置；前提是不引入循环 import。iam 另经 `interface/python/auth` 暴露 `get_current_user(token) -> CurrentUserResp`（全量身份/权限字段）；消费方在 infrastructure adapter 解析一次，**功能/数据权限在本地判断**（分布式模型：iam 只发身份与权限快照，不逐次鉴权）。monitor 的 `AuthenticationPort` + 本地 `CurrentUser` / `requires_permission` 即此模式。**跨模块 ID 一律传裸值（`UUID` / `str`）**，由各模块自己的值对象承接；禁止把本模块的 ID VO 实例直接传给另一模块。

## 版本与发布

**版本源**：后端 `[project].version`（`pyproject.toml`，`uv.lock` 同步）与前端 `web/package.json` **独立**，不要求两边数字对齐；非平台模块仓同理，由模块仓自持版本。非平台模块的后端版本在 `app/<module>/pyproject.toml`、前端版本在 `web/src/features/<module>/package.json`——monitor 的「版本信息」页按这两个位置读取展示。

**语义**：
- **app（后端）按 API 契约用 SemVer**：新增端口/字段 → minor；修复 → patch；删除/改语义/改鉴权 → major。`0.x` 阶段 API 不承诺稳定，破坏性变更可用 minor 承载，但要在发布说明里写明。
- **web（前端）是发布标识，不按 API 契约套**：patch = 只修 bug/样式/文案、不依赖新后端能力；minor = 新页面/新交互，可依赖**新增的**后端能力；major = 前端架构/交互大改，或与后端一起做破坏性变更。
- **真正要守的兼容性轴是「后端 ↔ 已部署的旧前端」**：浏览器可能还跑旧 bundle。后端加接口/字段直接加；删除/改接口按 app major 处理（`0.x` 用 minor + 发布说明）。

**Tag**（lightweight）：
- 按产物分开：`app/vX.Y.Z`、`web/vX.Y.Z`；非平台模块仓同样按 app/web 分开。
- 同批发布：两个 tag 指向 main 上的 no-ff 发布合并提交。
- 单独发布：只给变更的一侧打 tag，打在它的版本号提交/发布提交上。

**提交**：dev 上的版本号调整用 `chore: ...`；main 上的发布合并用 `chore(release): ...`（`--no-ff`）；发布正文写清配套版本（如 `app 0.3.0 + web 0.2.1`）。提交消息约定用 commitizen 校验：平台仓已装 commit-msg 钩子（pre-commit + `cz check`），新 clone 执行一次 `uv run pre-commit install`；也可手动 `uv run cz check --rev-range <base>..HEAD`。

**契约面**（版本号覆盖哪些对外承诺）：
- **app**：HTTP API；`interface/python` 公开 Python API；模块接入约定（`bootstrap`、资源/权限声明、`core.modules`）；`core` 公开门面（persistence / cache / event bus / settings 基类）。
- **web**：`FeatureModule` / `WorkspaceRef` / `MenuLink` 与路由发现规则；`@shared/*` 导出；workspace 壳行为。
- 对模块契约的破坏性变更按对应侧（app / web）的破坏性版本处理；`0.x` 期间用 minor 承载并在发布说明写明。

**模块兼容范围**：**模块不在自己的 CLAUDE.md 或文档中手写平台版本范围**；这是平台层要统一提供的规约——机读元数据（如模块 `pyproject.toml` 的 `[tool.orange]` 或 `package.json` 自定义字段）+ 启动/CI 校验，并在版本信息页展示，后续在平台层实现。平台当前不是可安装的发布包，**不要**把版本范围写进 `[project].dependencies` 或 `peerDependencies`（包管理器会去仓库解析）。现阶段模块与平台目录链接、一起构建，实际兼容性由构建/联调兜底。

## 运行

```bash
# 起库（dev：base + override 叠加；override 不入库，负责端口与独立项目名；.env 按 compose 文件所在目录读取）
docker compose -f docker/docker-compose-base.yaml -f docker/docker-compose.override.yaml up -d

# 起全栈（NAS/生产：docker-compose.yaml 已 include 基础栈）
docker compose -f docker/docker-compose.yaml up -d

uv run run.py                         # 起服务
uv run python -m scripts.migrate      # 手动迁移（auto_migrate 关闭时用）

# 构建镜像（docker/build_images.py 组装上下文，模块链接自动解引用）
uv run python docker/build_images.py all   # 或 web / app；--cn 用国内源
# 跨架构加 --platform linux/amd64；构建容器走代理加 --proxy http://host.docker.internal:10002
# 发布用 --app-image / --web-image 指定镜像名
```

**首个超管**：由 `iam/bootstrap.py` 硬编码初始化（`admin` / `admin123`，`need_change_password=True`，幂等——库中已有超管则跳过）。

## 命令/工具习惯

- 所有命令经 `uv` 执行，**不直接用 `python`**：
  - **根目录脚本**：`uv run <script>.py`（如 `uv run run.py`）
  - **子目录脚本**：`uv run python -m <包>.<模块>`（如 `uv run python -m scripts.migrate`）
    —— `sys.path[0]` 是脚本所在目录，子目录里直接跑会 `import app` 失败

- **代码检查（手动执行 + CI 门禁）**：
  - 后端：`uv run ruff check .`；链接模块用**显式路径** `uv run ruff check app/<module>`（默认遍历会被 `.gitignore` 跳过）；
  - 前端：在 `web/` 下 `pnpm lint`；链接模块 `pnpm lint:module <module>`（ESLint 默认不下钻符号链接）；
  - 提交消息：平台仓已装 **commit-msg 钩子**（pre-commit + commitizen，只校验提交消息；ruff / eslint 不进钩子）。新 clone 执行一次 `uv run pre-commit install`；`pre-commit install` 会把当前 `.venv` 的解释器路径写死，重建虚拟环境后需重跑。
  - 手动校验：`uv run cz check --rev-range origin/dev..HEAD`（或 `-m "..."` / `--commit-msg-file`）。
  - 模块仓目前没有 uv 环境，本地只能靠全局 `cz` / `uvx`（或什么都不装），强制靠模块仓 CI。模块仓的 commit 历史在平台仓查不到。
- **测试**：`uv run pytest`（当前不连 DB）；目录 `tests/{module}/{layer}/test_<subject>.py`，`layer ∈ domain / application / infrastructure`（core 另有 `utils/`），按层分开、不逐级镜像 `app/` 子包；跨模块检查放 `tests/` 根。**各模块测各自的、各层测各自的**，不跨层混测；公共构造器在 `tests/factories.py`，L3 fake 端口在 `tests/fakes.py`。独立模块测试放模块仓 `tests/tools/`，经平台 `tests/tools` 目录链接接入。
