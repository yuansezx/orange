# 第三方模块仓接入平台：后端 + 前端

> 面向**独立模块仓**（如 `orange-tools`）从零接入平台宿主。平台只约束「宿主装配面」，不约束模块内部的分层 / DDD 强弱 / 目录风格。
> 单个平台能力的契约细节见 `docs/iam-integration.md`、`docs/collaboration-integration.md`、`docs/monitor-integration.md`；平台全局约定以根 `CLAUDE.md` / `web/CLAUDE.md` 为准。

## 1. 仓库结构与目录链接

模块真身放在独立仓，平台通过**目录链接**挂入（链接路径进平台 `.gitignore`，仓库名不进入平台配置）：

```
<module-repo>/
├── app/<module>/                    →  平台 app/<module>
│   ├── __init__.py                  # 可选 DB_CONNECTION
│   ├── bootstrap.py                 # 可选：资源/权限注册、事件订阅、后台任务
│   ├── pyproject.toml               # 模块后端依赖与版本
│   ├── config_example.yaml          # 模块配置分节示例（仅文档，不参与运行时加载）
│   ├── CLAUDE.md                    # 模块内部约定
│   ├── domain/ application/ infrastructure/ interface/
│   └── tests（或仓库 tests/<module>） → 平台 tests/<module>
├── web/src/features/<module>/       →  平台 web/src/features/<module>
│   ├── index.ts                     # FeatureModule 门面
│   ├── package.json                 # 模块前端版本（不重复宿主依赖）
│   └── ...
└── tests/<module>/                  →  平台 tests/<module>
```

平台侧要做的接线：

- 根 `pyproject.toml` 的 `[tool.uv.workspace] members` 按**链接路径**声明，如 `members = ["app/tools"]`；模块依赖写在 `app/<module>/pyproject.toml`，平台统一维护 `uv.lock`；安装用 `uv sync --all-packages`。
- 前端 `web/pnpm-workspace.yaml` 的 `packages: ['src/features/*']` 自动发现链接目录；Vite 的 `modulePathPlugin` 会把解析到的仓外真实路径改写回宿主链接路径，模块内裸依赖从平台 `web/node_modules` 解析；如 dev server 因链接拒绝访问（403），用 `ORANGE_MODULE_ROOTS` 放行。
- 模块测试目录链接到平台 `tests/<module>` 后，平台根 `uv run pytest` 可发现模块测试（测试 import `app.<module>`；`tests/` 及子目录需有 `__init__.py`）。
- 构建镜像由平台 `uv run python docker/build_images.py all` 完成，脚本会解引用符号链接把模块打包进上下文。
- 平台不感知模块仓库；模块仓按 `app/vX.Y.Z` / `web/vX.Y.Z` 独立发布，版本源分别是模块后端 `pyproject.toml` 与模块前端 `package.json`。

## 2. 后端模块接入

### 2.1 目录与约定入口

平台按约定发现模块，不需要在平台代码里登记模块名：

| 约定 | 路径 / 行为 | 缺失时 |
|---|---|---|
| 模块启用 | 平台配置 `core.modules` 列出模块名 | — |
| 路由 | `app.<module>.interface.http.router` 暴露 `router`，挂载到 `/api/<module>` | 跳过（不报错） |
| 启动钩子 | `app.<module>.bootstrap.bootstrap()`，按 `core.modules` 顺序调用 | 跳过 |
| 数据库 | `app.<module>/__init__.py` 的 `DB_CONNECTION` 声明逻辑连接名 | 视为无持久化，跳过模型与迁移 |
| 模型 | `app.<module>.infrastructure.persistence.{orm}.{backend}.models` 汇总导出（`__init__.py` 必须 re-export 所有模型，否则 Tortoise 发现不到） | 有 `DB_CONNECTION` 时启动失败 |
| 组合根 | `app.<module>.interface.dependences` 提供 `get_*` | 模块自行组织 |

**依赖方向**：`interface → application → domain`；`infrastructure → application（仅 ports/queries 及契约类型）/ domain`；`application/domain` 不反向依赖基础设施。`core` 不依赖业务模块；模块只能依赖同层或更内层的 `core`，`app.core` 顶层是基础设施门面（只有模块 `infrastructure` / `bootstrap` 可 import）。

### 2.2 `DB_CONNECTION` 与持久化

- 在 `app/<module>/__init__.py` 写 `DB_CONNECTION = 'default'`（**纯常量**，不放重副作用/不拖入其它层 import）。连接名是 dev 与 ops 的契约，物理连接由平台配置 `core.persistence.connections.<name>` 决定（`backend` 为引擎方言），**模块不自带连接定义或凭据**。
- **缺省或为 `None` 表示模块不用数据库**：core 跳过它的 Tortoise app 与 aerich 迁移，也不要求存在 models 目录；真正用 DB 的模块必须显式声明 `DB_CONNECTION`（漏写会被当成无库）。
- 方言目录按「模块连接的 `backend`」确定：`app.<module>.infrastructure.persistence.{orm}.{backend}/{models,repositories,queries}`；组合根通过 `core.infrastructure.persistence.module_infra('<module>', 'repositories')` 动态取方言实现，**不要硬编码 backend**。
- 事务：应用层用组合根注入的 `InTransactionType`（构造自 `persistence.get_in_transaction('<module>')`）；Tortoise 事务连接按 task ContextVar 自动绑定。同库时业务写、审计写入等在同一事务内提交。
- 迁移：aerich 逐模块执行（`auto_migrate` 开关或平台手动迁移脚本）；迁移目录/账本由平台管理，模块只管模型。
- 其它 core 门面（cache / object_storage / authz / events）由组合根按平台配置装配；连接名选择走模块设置（如 `artifact_storage.connection: default`），由 core 注入 client，桶名 / key 布局 / 错误映射归模块 adapter；core 未提供该 kind 时才允许在模块自己的 settings 里定义连接。模块不提供的连接/装配未命中应在启动/装配时 fail-fast。

### 2.3 配置分层

- 平台配置是分节 YAML（`core` + 各模块分节）+ `.env`；优先级：**init > 环境变量 > .env > YAML > secret**。
- 模块设置类继承 `app.core.infrastructure.settings.AppBaseSettings`，用 `SettingsConfigDict(yaml_file=[...], yaml_config_section='<module>', ...)`（参考 `app/tools/infrastructure/settings.py`）；`config_example.yaml` 放模块仓仅作部署参考，运行时把 `<module>:` 分节合并进平台配置。
- **配置只在边缘加载、值流入内层**：`domain` / `application` 不 import settings；`infrastructure/settings.py` 读取配置，组合根 `interface/dependences.py` 把实现与标量注入应用服务。真正的领域不变式硬编码在实体，不把配置当万能开关。

### 2.4 启动钩子 `bootstrap.py`

`core.start()` 在初始化持久化 / 缓存 / 对象存储 / 授权引擎之后，按 `core.modules` 顺序调用各模块 `bootstrap.bootstrap()`；之后启动后台任务与事件 relay。常见职责：

1. **资源 / 权限目录声明**：用 iam 公开 API `register_module_resources('<module>', [...])` 幂等注册；`PermissionSurfaceEnum.USER` / `ADMIN` 标权限归属（`surface` 只做展示，不参与授权）；对账 pass 会软删本模块已无代码声明的 `SYSTEM` 条目。示例见 `app/tools/bootstrap.py`。**声明固定放模块自己的 `bootstrap.py`**。
2. **跨模块事件订阅**：例如 collaboration 的组生命周期事件在 bootstrap 注册回调（`register_group_dissolved_listener` 等）；回调接收裸 UUID，**必须幂等**（at-least-once / 乱序）。
3. **后台任务**：用 `core.infrastructure.background.register(worker)` 注册常驻任务（`start()/stop()`）；只放无事件可等、按时间/状态轮询、轻量 IO、幂等可自愈的任务。手动触发用命令（如 `trigger()`）而不是事件。
4. **外部资源就绪检查**：如对象存储 bucket `ensure_ready()`（fail-fast）。

模块 `__init__.py` 只放纯常量（如 `DB_CONNECTION`）；有副作用或依赖其它层类型的声明一律放 `bootstrap.py`，避免 `import app.<module>.domain.*` 时拖入应用层 / 循环导入。

### 2.5 HTTP 边界与组合根

- `interface/http/router.py` 暴露 `router`；平台以 `prefix='/api/<module>'` 挂载。**管理侧统一 `/api/<module>/admin/*`**：独立 `admin_router` 聚合到 `router`（参考 `app/tools/interface/http/router.py`）。`monitor` 是已知例外（只有管理侧，暂不加 `admin` 前缀）。
- `interface/dependences.py` 是组合根：纯函数 `get_*`，被 HTTP `Depends`、bootstrap、Python API 共用；**实现必须无状态**（重客户端由 core 单例持有，不在 `get_*` 里新建长连接/有状态依赖）。
- 身份提取在接口层：HTTP `Depends(get_current_user)` 从 `Authorization: Bearer` 取身份交给认证端口；**授权判定是应用规则，放 application 层**。HTTP 层只做 `kind → 状态码` 映射。
- 请求元数据：`core.interface.http.dependencies.get_request_meta` 构造 `RequestMeta(request_id, ip, user_agent)`，在 HTTP 边界显式传给写用例（`request_meta: RequestMeta | None = None`；`None` 表示非请求上下文，HTTP 必传）。
- 成功侧不套信封；错误统一 `{code, message, details}`，由 core 的全局异常处理映射：`VALIDATION→400 / UNAUTHENTICATED→401 / FORBIDDEN→403 / NOT_FOUND→404 / CONFLICT→409`，未捕获 → 500（不泄露内部）。

### 2.6 异常与错误码

- 两条根：`core.exceptions.InfrastructureBaseException`（技术中立）与 `BusinessBaseException`（业务，`code` + `kind` + 可选 `details`）。模块可自建业务根，但最终继承 `BusinessBaseException`（参考 `app/tools/domain/shared/exceptions.py`）。
- 错误码命名 `<MODULE>_<业务概念>_<条件>`（业务概念取稳定领域词/聚合根，不取目录名）；`code` 是稳定机读契约，不随意改；模块自持命名空间（平台异常 code 扫描测试不扫模块仓）。
- 基础层负责「库异常 → 中立」；应用层做「中立 → 业务」；基础设施层不 import 业务异常（端口接口例外）。跨模块按 `BusinessBaseException.code` 翻译需要翻译的那类，不 import 对方异常类。

### 2.7 接入 iam / collaboration / monitor（跨模块）

- **允许的跨模块调用**：模块的 `infrastructure/adapters/*` 或 `bootstrap.py` 调用其他模块的 `app.<other>.interface.python`；`application` / `domain` 只 import `app.contracts.<provider>`（消费侧标准模型 / 共享词汇）或自己的类型。**不 import 其他模块的 domain/application/schema**，也不把其他模块的内部事件/值对象当契约（跨模块回调按裸值过边界）。
- 契约（`app.contracts.iam` / `app.contracts.collaboration`）不是提供方的 wire 协议：提供方不 import 契约；消费方 adapter 在边界传裸值（VO 取 `.value`）、响应用 `ContractModel.model_validate(resp.model_dump())` 映射。
- 各能力接入细节分别见：
  - 认证、`CurrentUser`、功能码装饰器、数据范围、资源权限目录：`docs/iam-integration.md`
  - 协作组能力判定、资源登记、共享、生命周期事件、契约词汇：`docs/collaboration-integration.md`
  - 审计写入与查询、应用日志、版本信息：`docs/monitor-integration.md`
- 权限入口约定：功能码门禁用 `requires_permission(...)`（DNF：逗号分隔参数之间「或」、元组内「与」；超管旁路）；敏感管理动作可叠 `requires_session`（仅交互式会话）。模块在 `bootstrap` 用 iam `RegisterResourceReq` / `RegisterPermissionReq` 声明资源与权限；用户侧动作不加前缀，管理侧统一 `admin_*`（`/api/<module>/admin/*`）。

### 2.8 测试

- 模块测试放模块仓 `tests/<module>/{domain,application,infrastructure}/`，按层分开；平台仓 `tests/<module>` 链接接入后统一 `uv run pytest` 发现。当前平台测试不连 DB（纯领域 / 工具 / fake 端口）；L2 仓储 / L3 HTTP 后续按平台节奏补。
- 建议覆盖：adapter 映射测试（provider 响应 → 契约模型 / 异常翻译）、application fake 端口测试、import 守卫（`application`/`domain` 不得 import `app.<other>` 提供方）、跨模块事件回调幂等。
- 平台侧已对**链接进来的模块**运行模块边界守卫（`tests/test_module_boundaries.py`）；异常 code 扫描只覆盖平台模块命名空间，模块自持 `MODULE_*` 前缀。

### 2.9 后端最小接入清单

1. 建 `app/<module>/`，写 `__init__.py`（`DB_CONNECTION` 或省略）、`bootstrap.py`、`interface/http/router.py`、`interface/dependences.py`、`infrastructure/settings.py`（如需配置）。
2. 链接到平台 `app/<module>`，平台根 `pyproject.toml` 加 `members = ["app/<module>"]`，`.gitignore` 忽略链接路径；`uv sync --all-packages`。
3. 平台配置 `core.modules` 加入 `<module>`（注意顺序：`iam` 在依赖它的模块前），按需合并模块配置分节；如用 DB，声明 `DB_CONNECTION` 并提供 `...persistence.{orm}.{backend}.models/__init__.py` + 迁移。
4. 按需接 auth / collaboration / monitor（适配器 + 契约；权限目录放 `bootstrap`）。
5. 模块测试目录链接到平台 `tests/<module>`，在平台根 `uv run pytest`、`uv run ruff check app/<module>` 通过。

## 3. 前端模块接入

### 3.1 门面 `index.ts`

模块前端目录放 `web/src/features/<module>/` 并链接到平台；`index.ts` 导出 `feature: FeatureModule`，组合根用 `import.meta.glob('../features/*/index.ts', { eager: true })` 构建期自动发现（不导出 `feature` 或目录不存在即跳过；控制台级切片不导出 `feature`）。

```ts
import { createElement, lazy } from 'react'
import type { FeatureModule } from '@shared/navigation'
import { IconBox } from '@shared/ui'

const HomePage = lazy(() => import('./home/HomePage'))
const AdminListPage = lazy(() => import('./admin/AdminListPage'))

export const feature: FeatureModule = {
  name: 'my-module',                  // 与后端模块同名（/api/<module>），也是路由/权限前缀
  label: '示例模块',
  order: 10,                         // 模块仓从 10 起（平台保留 0–9）
  icon: createElement(IconBox, { size: 20 }),
  workspace: {
    key: 'mymodule',                 // 用户侧 workspace；缺省自成一 workspace
    label: '示例',
    basePath: 'mymodule',
    order: 10,
    systemSidebarBehavior: 'push',   // 'push' 挤占 | 'overlay' 悬浮
  },
  groups: [                          // 用户侧菜单分组
    {
      key: 'my-module',
      label: '示例',
      icon: createElement(IconBox, { size: 16 }),
      links: [
        {
          key: 'my-module-home',
          label: '首页',
          path: 'home',              // → /mymodule/my-module/home
          permission: 'my_module:item:read', // 缺省 = 永远可见
          icon: createElement(IconBox, { size: 16 }),
          element: createElement(HomePage),
        },
      ],
    },
  ],
  admin: [                           // 可选：贡献到平台统一后台管理 /admin/<feature>/<path>
    {
      key: 'my-module-admin',
      label: '示例管理',
      links: [
        {
          key: 'my-module-admin-list',
          label: '条目管理',
          path: 'items',
          permission: 'my_module:item:admin_read',
          element: createElement(AdminListPage),
        },
      ],
    },
  ],
  // settings?: [{ key, label, links: [{ path, ... }] }] → /account/<feature>/<path>
}
```

要点：

- **字段**：`name`（= 后端模块名）、`label`、`icon`（只从 `@shared/ui` 取图标）、`order`（模块仓从 10 起；平台 0–9，同号按 `name`/key 字母序）、`workspace`、`groups`、`admin`、`settings`。
- **路由一处声明**：每个 `MenuLink` 同时承载菜单与路由 `{ key, label, path, permission?, icon?, hidden?, element }`；`hidden: true` 只注册路由不展示（详情页等深链）；`element` 用 `createElement(lazy(...))`。
- **路径**：用户侧 `/{workspace.basePath}/{feature.name}/{path}`；管理侧 `/admin/{feature.name}/{path}`；个人中心 `/account/{feature.name}/{path}`。`workspace` 已声明为 admin 时不要再用 `admin` 通道，否则重复挂载。
- **菜单可见性**：前端声明 + `usePermission().can(code)` 过滤（超管旁路）；过滤只是 UX，后端 403 兜底；不在前端放「模块启用清单」。
- **workspace 布局**：缺省用平台统一 `WorkspaceLayout`（左上 workspace 侧栏 + 内容 + context panel）；只有确实需要自定义结构才提供 `WorkspaceRef.layout`（组件自行渲染 `<Outlet />`，系统壳与 `WorkspaceThemeProvider` 仍在外层，可按需渲染 `<WorkspaceContextPanel />`）。
- **协作组资源入口**：模块可调 `registerModuleGroupRoute(moduleCode, { label, groupListRoute })` 让 collaboration 组详情「资源」Tab 下钻到模块内列表；`registerResourceRoute` 登记单资源路由。参考 `web/src/features/tools/index.ts`。

### 3.2 HTTP、状态与主题约定

- 调后端统一走 `@shared/api` 的 `get/post/put/del<T>`（axios 封装，自动带 `Authorization: Bearer`，错误归一为 `ApiError`，可读 `code/message/details`）；模块接口路径以 `/api/<module>` 开头，管理侧走 `/api/<module>/admin/*`。长任务可用请求级 `timeout` 选项。
- 服务器状态用 TanStack Query，客户端状态用 zustand；表单用 antd `Form`。
- 颜色走 `@shared/theme/tokens`；workspace 内取色用 `useWorkspacePalette()`，不写死 hex；语义 Tag 遵守平台强调边界。
- 跨端默认一份响应式实现；`<Platform desktop={} mobile={} />`（`@shared/platform`）是逃生口，仅在两端行为/结构确有分叉时使用；共用组件放 `components/`，分叉才进 `components/desktop|mobile`。
- 跨 feature 只能经 `@features/<name>` 门面；禁止 import `@app` 或深入其他 feature 内部路径；图标禁止直接 import `@tabler/icons-react`；依赖单向 `app → features → shared`。
- 展示约定：用户身份展示按空间分层（列表只 `username`、选择器 `昵称（username）`、详情分开），格式化用 `shared/ui/userLabel.ts`；「部门 / 协作组 / 公开 / 个人」来源 Tag 用 `@shared/ui` 的 `SourceTag`。

### 3.3 依赖与构建

- `web/src/features/<module>/package.json`：只写模块自己的版本与额外依赖；**宿主已有的依赖（react / antd / antd-mobile / @tanstack/react-query / axios 等）不要重复声明**；lock 由平台统一维护，模块仓不提交 lock。需要新依赖先确认再加。
- 平台开发：在平台 `web/` 下 `pnpm dev`（Vite 自动发现链接 feature）；构建/镜像由平台 `uv run python docker/build_images.py` 统一处理。
- 模块 lint：在平台 `web/` 下 `pnpm lint:module <module>`（ESLint 默认不下钻符号链接，必须用显式模块脚本）；也可在模块仓维护自己的检查，但以平台 `pnpm build`（`tsc -b && vite build`）类型检查为准。
- 模块前端版本 = `web/src/features/<module>/package.json` 的 `version`，monitor「版本信息」页从该文件与后端 `app/<module>/pyproject.toml` 读取。

## 4. 常见坑

- 忘记在平台 `core.modules` 加模块名 → 路由 / bootstrap / 模型都不生效；或忘记 `DB_CONNECTION` → 被视为无库，迁移不建表。
- `models/__init__.py` 忘记 re-export 模型 → Tortoise 发现不到该表。
- `application` / `domain` import 其他模块提供方或 settings → 违反依赖方向 / 配置分层；生产代码与测试会在平台边界守卫中暴露。
- 模块链接目录进平台 `.gitignore`，平台 `pyproject.toml` 用**链接路径**声明 members，不写仓库名 / 真实路径。
- 前端 `order` 若用平台 0–9 号段会抢占平台位置；模块仓统一 ≥10。
- 菜单 `path` 必须相对 workspace / admin 根，不能带前导 `/` 或重复模块名；修改菜单要同步对齐权限码，否则菜单消失或 403。
- `Config` 示例放模块仓仅作文档；真实运行配置分节合并到平台配置，不要在模块里另建配置加载体系。
- 模块不要声明平台版本范围到依赖或文档（兼容规约后续由平台统一提供）。

## 5. 相关文档

- `CLAUDE.md`（平台架构、模块边界、运行/发版）
- `web/CLAUDE.md`（前端约定、导航/menu/order）
- `docs/iam-integration.md` / `docs/collaboration-integration.md` / `docs/monitor-integration.md`
- 参考实现：`orange-tools`（`app/tools/`、`web/src/features/tools/`）
