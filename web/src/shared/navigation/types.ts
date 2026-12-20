import type { ComponentType, ReactNode } from 'react'

import type { WorkspacePalette } from '@shared/theme/tokens'

/**
 * 应用壳内的一条菜单项——**同时承载它的路由**（菜单与路由一处声明，杜绝"菜单指向不存在的页"）。
 * 与后端约定：菜单归前端；`permission` 缺失即永远可见。
 */
export interface MenuLink {
  key: string
  label: string
  /** 相对应用壳的路径（如 `users` → `/admin/users`）。 */
  path: string
  /** 需要的功能权限码（`module:resource:action`）；缺省 = 永远可见。 */
  permission?: string
  /** 菜单图标（ReactNode）；缺省无图标。 */
  icon?: ReactNode
  /** 只注册路由、不在导航中展示（详情页等深链）；缺省为普通菜单项。 */
  hidden?: boolean
  element: ReactNode
}

/** 应用壳侧栏里的一个菜单分组（如 iam 组、系统监控组）。 */
export interface MenuGroup {
  key: string
  label: string
  /** 折叠轨道态下的分组图标。 */
  icon?: ReactNode
  links: MenuLink[]
}

export type SystemSidebarState = 'hidden' | 'rail' | 'expanded'
export type SystemSidebarBehavior = 'push' | 'overlay'

/** 自定义 workspace 布局能拿到的最小 workspace 信息（shared 层不认识完整 WorkspaceNav）。 */
export interface WorkspaceDescriptor {
  key: string
  label: string
  basePath: string
}

/**
 * workspace 自定义布局逃生口：组件自行渲染 `<Outlet />`，可不要默认左/右栏。
 * 系统壳与 `WorkspaceThemeProvider` 仍在外层；详情右栏的 context 也会提供，
 * 需要时自己渲染 `<WorkspaceContextPanel />`。
 */
export type WorkspaceLayoutComponent = ComponentType<{ workspace: WorkspaceDescriptor }>

/**
 * 用户视角的系统级模块（Workspace）。一个 workspace 可包含多个 feature：
 * 后台管理包含 iam / monitor；独立 feature 可自成一 workspace。
 * 路由：`{basePath}/{feature.name}/{path}`。
 */
export interface WorkspaceRef {
  key: string
  label: string
  basePath: string
  /**
   * 系统侧栏排序：数值越小越靠前；平台保留 0–9，模块仓从 10 起；
   * 缺省排最后；同号按 workspace key 字母序。
   */
  order?: number
  /**
   * workspace 内容与系统栏的关系：`push` 挤占 / `overlay` 悬浮。
   * 系统栏的三态与默认值归系统统一管理，workspace 不参与。
   */
  systemSidebarBehavior?: SystemSidebarBehavior
  /** workspace 级配色覆盖；缺省用 `defaultWorkspacePalette`。 */
  theme?: Partial<WorkspacePalette>
  /** 自定义 workspace 布局；缺省用统一 `WorkspaceLayout`（左中右）。 */
  layout?: WorkspaceLayoutComponent
}

/**
 * 平台级「后台管理」workspace 的唯一定义（技术管理 + 平台级管理页）。
 * 模块的管理页走 `FeatureModule.admin` 贡献；业务模块也可按需贡献，不强制。
 */
export const ADMIN_WORKSPACE: WorkspaceRef = {
  key: 'admin',
  label: '后台管理',
  basePath: 'admin',
  order: 0,
  systemSidebarBehavior: 'push',
}

/** 模块递给应用壳的布局偏好。 */
export interface ShellPreference {
  content?: 'standard' | 'full'
  /** v1 只实现 push；overlay 留给后续沉浸模块。 */
  leftMode?: 'push' | 'overlay'
}

/** 业务模块递给应用壳的菜单分组（由门面 `index.ts` 导出）。 */
export interface FeatureModule {
  name: string
  /** 模块级展示名（workspace 内部菜单用）；缺省回退到首个分组名或 name。 */
  label?: string
  /**
   * 菜单模块排序：同时作用于所在 workspace 内的 feature 分组与后台管理 sidebar；
   * 数值越小越靠前，平台保留 0–9，模块仓从 10 起；缺省排最后；同号按模块 name 字母序。
   */
  order?: number
  icon?: ReactNode
  /** 归属的用户视角 workspace；缺省自成一 workspace。 */
  workspace?: WorkspaceRef
  shell?: ShellPreference
  /** 用户侧菜单；归属 `workspace`（缺省自成一 workspace）。 */
  groups?: MenuGroup[]
  /**
   * 贡献到「后台管理」的菜单分组——管理页的**可选展示归宿**。
   * 路径相对 admin workspace：`/admin/{feature}/{path}`；可与 groups 并存。
   * 注意：`admin_*` 是管理侧 API / 权限的前缀，与前端放在哪个 workspace 正交；
   * 业务模块的管理页可以留在自己的 workspace，需要时再移到 / 再推一份到后台管理。
   */
  admin?: MenuGroup[]
  /** 该模块向「个人中心」贡献的设置分组。 */
  settings?: SettingsGroup[]
}

/** 模块贡献给个人中心的设置分组（path 相对 `/account/{feature}`）。 */
export interface SettingsGroup {
  key: string
  label: string
  links: MenuLink[]
}

/** 聚合后的个人中心设置链接。 */
export interface AccountSettingsLink extends MenuLink {
  /** 相对 `/account` 的路径，如 `iam/profile`。 */
  settingsPath: string
  /** 不含前导 `/` 的完整路径，如 `account/iam/profile`。 */
  fullPath: string
  featureKey: string
}

export interface AccountSettingsGroup extends Omit<SettingsGroup, 'links'> {
  links: AccountSettingsLink[]
}

/** 聚合后的菜单项：在 MenuLink 基础上补完整路径与归属。 */
export interface NavLink extends MenuLink {
  /** 不含前导 `/` 的完整路径，如 `admin/iam/users`。 */
  fullPath: string
  /** 相对 workspace 的路径，如 `iam/users`。 */
  featurePath: string
  featureKey: string
  workspaceKey: string
  shell?: ShellPreference
}

/** 聚合后的菜单分组。 */
export interface NavGroup extends Omit<MenuGroup, 'links'> {
  links: NavLink[]
}
