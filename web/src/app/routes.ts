import { createElement } from 'react'
import type { ReactNode } from 'react'

import { ADMIN_WORKSPACE } from '@shared/navigation'
import { IconShieldLock } from '@shared/ui'
import type {
  AccountSettingsGroup,
  FeatureModule,
  MenuGroup,
  MenuLink,
  NavGroup,
  NavLink,
  SystemSidebarBehavior,
  WorkspaceLayoutComponent,
  WorkspaceRef,
} from '@shared/navigation'
import type { WorkspacePalette } from '@shared/theme/tokens'

/**
 * 组合根：**构建期发现**模块型切片——扫描 `features/<module>/index.ts`，取门面导出的 `feature`。
 *
 * 用 glob 而非硬编码清单：目录不存在即跳过。这样开源仓缺少闭源模块时不会出现
 * 指向不存在目录的 import，新增模块也不必回来登记。控制台级切片（如 auth）
 * 不导出 `feature`，自然不进入本表。
 *
 * 运行时不做模块开关：可见性由后端权限码过滤菜单承担，前端不再放第二份「启用清单」。
 */
const discovered = import.meta.glob<{ feature?: FeatureModule }>('../features/*/index.ts', {
  eager: true,
})

export const features: FeatureModule[] = Object.keys(discovered)
  .sort()
  .map((path) => discovered[path].feature)
  .filter((feature): feature is FeatureModule => feature !== undefined)

/** workspace 内部的 feature（实现模块）。 */
export interface FeatureNav {
  key: string
  label: string
  icon?: ReactNode
  order?: number
  groups: NavGroup[]
}

/**
 * 用户视角的系统级模块。一个 workspace 可包含多个 feature：
 * 后台管理（admin）= iam + monitor；无 workspace 声明的 feature 自成一 workspace。
 */
export interface WorkspaceNav {
  key: string
  label: string
  icon?: ReactNode
  basePath: string
  order?: number
  systemSidebarBehavior?: SystemSidebarBehavior
  /** workspace 级配色覆盖（同一 workspace 多 feature 时浅合并，后者覆盖前者）。 */
  theme?: Partial<WorkspacePalette>
  /** 自定义 workspace 布局；同一 workspace 以最后声明者为准。 */
  layout?: WorkspaceLayoutComponent
  features: FeatureNav[]
}

function workspaceOfFeature(feature: FeatureModule, fallbackLabel: string): WorkspaceRef {
  return (
    feature.workspace ?? {
      key: feature.name,
      label: feature.label ?? fallbackLabel,
      basePath: feature.name,
    }
  )
}

function toNavLink(
  workspace: WorkspaceRef,
  feature: FeatureModule,
  link: MenuLink,
): NavLink {
  return {
    ...link,
    fullPath: `${workspace.basePath}/${feature.name}/${link.path}`,
    featurePath: `${feature.name}/${link.path}`,
    featureKey: feature.name,
    workspaceKey: workspace.key,
    shell: feature.shell,
  }
}

const workspaceMap = new Map<string, WorkspaceNav>()

function ensureWorkspace(ref: WorkspaceRef, feature: FeatureModule): WorkspaceNav {
  let workspace = workspaceMap.get(ref.key)
  if (!workspace) {
    workspace = {
      key: ref.key,
      label: ref.label,
      icon: feature.icon,
      basePath: ref.basePath,
      order: ref.order,
      systemSidebarBehavior: ref.systemSidebarBehavior,
      theme: ref.theme,
      layout: ref.layout,
      features: [],
    }
    workspaceMap.set(ref.key, workspace)
  }
  if (!workspace.icon) workspace.icon = feature.icon
  if (ref.theme) {
    workspace.theme = { ...workspace.theme, ...ref.theme }
  }
  if (ref.layout) workspace.layout = ref.layout
  return workspace
}

function toNavGroups(ref: WorkspaceRef, feature: FeatureModule,
                     groups: MenuGroup[]): NavGroup[] {
  return groups.map((group) => ({
    ...group,
    links: group.links.map((link) => toNavLink(ref, feature, link)),
  }))
}

for (const feature of features) {
  // 用户侧：归 feature 自己声明的 workspace（缺省自成一 workspace）。
  const userGroups = feature.groups ?? []
  if (userGroups.length > 0) {
    const workspaceRef = workspaceOfFeature(feature, userGroups[0].label)
    const groups = toNavGroups(workspaceRef, feature, userGroups)
    ensureWorkspace(workspaceRef, feature).features.push({
      key: feature.name,
      label: feature.label ?? groups[0].label,
      icon: feature.icon,
      order: feature.order,
      groups,
    })
  }

  // 管理侧：贡献到平台统一的后台管理（技术管理页）。
  const adminGroups = feature.admin ?? []
  if (adminGroups.length > 0) {
    const groups = toNavGroups(ADMIN_WORKSPACE, feature, adminGroups)
    ensureWorkspace(ADMIN_WORKSPACE, feature).features.push({
      key: feature.name,
      label: feature.label ?? groups[0].label,
      icon: feature.icon,
      order: feature.order,
      groups,
    })
  }
}

// 后台管理是平台统一入口，图标固定；否则会被首个贡献管理页的模块图标带偏
// （例如 collaboration 排在最前时，后台管理与协作 workspace 会同图标）。
const adminWorkspace = workspaceMap.get(ADMIN_WORKSPACE.key)
if (adminWorkspace) {
  adminWorkspace.icon = createElement(IconShieldLock, { size: 20 })
}

const DEFAULT_ORDER = Number.MAX_SAFE_INTEGER

/** 排序键：order 升序（缺省排最后）；同号按 key 字母序。 */
function compareOrderThenKey(
  a: { order?: number; key: string },
  b: { order?: number; key: string },
): number {
  const diff = (a.order ?? DEFAULT_ORDER) - (b.order ?? DEFAULT_ORDER)
  return diff !== 0 ? diff : a.key.localeCompare(b.key)
}

/** 系统级 workspace 列表（含内部的 feature/菜单）；workspace 与内部 feature 均按 order 排序。 */
export const workspaces: WorkspaceNav[] = [...workspaceMap.values()]
  .sort(compareOrderThenKey)
  .map((workspace) => ({
    ...workspace,
    features: [...workspace.features].sort(compareOrderThenKey),
  }))

/** 拉平后的全部菜单项（路由注册/当前页匹配用）。 */
export const menuLinks: NavLink[] = workspaces.flatMap((workspace) =>
  workspace.features.flatMap((feature) =>
    feature.groups.flatMap((group) => group.links),
  ),
)

/** 按功能权限过滤；feature 无可见页面则隐藏，workspace 全空则隐藏。 */
export function filterWorkspacesByPermission(
  items: WorkspaceNav[],
  can: (permission?: string) => boolean,
): WorkspaceNav[] {
  return items
    .map((workspace) => ({
      ...workspace,
      features: workspace.features
        .map((feature) => ({
          ...feature,
          groups: feature.groups
            .map((group) => ({
              ...group,
              links: group.links.filter((link) => can(link.permission)),
            }))
            .filter((group) => group.links.length > 0),
        }))
        // hidden 链接只供路由/详情匹配，不算"可见页面"。
        .filter((feature) =>
          feature.groups.some((group) => group.links.some((link) => !link.hidden)),
        ),
    }))
    .filter((workspace) => workspace.features.length > 0)
}

/** workspace 默认落地页：第一个有权限且非隐藏的菜单页。 */
export function workspaceHomePath(workspace: WorkspaceNav): string {
  const link = workspace.features
    .flatMap((feature) => feature.groups.flatMap((group) => group.links))
    .find((item) => !item.hidden)
  return link ? `/${link.fullPath}` : '/'
}

/** 当前 pathname 所属 workspace。 */
export function workspaceOfPath(
  items: WorkspaceNav[],
  pathname: string,
): WorkspaceNav | undefined {
  return items.find(
    (workspace) =>
      pathname === `/${workspace.basePath}` ||
      pathname.startsWith(`/${workspace.basePath}/`),
  )
}

/** 各 feature 贡献的个人中心设置分组（路径统一挂到 `/account/{feature}`）。 */
export const accountSettings: AccountSettingsGroup[] = features.flatMap((feature) =>
  (feature.settings ?? []).map((group) => ({
    ...group,
    links: group.links.map((link) => ({
      ...link,
      featureKey: feature.name,
      settingsPath: `${feature.name}/${link.path}`,
      fullPath: `account/${feature.name}/${link.path}`,
    })),
  })),
)

export const accountSettingsLinks = accountSettings.flatMap((group) => group.links)

/** 按权限过滤个人中心设置；空分组隐藏。 */
export function filterAccountSettings(
  groups: AccountSettingsGroup[],
  can: (permission?: string) => boolean,
): AccountSettingsGroup[] {
  return groups
    .map((group) => ({
      ...group,
      links: group.links.filter((link) => can(link.permission)),
    }))
    .filter((group) => group.links.length > 0)
}

/** 个人中心默认落地页；无可用设置时返回 null。 */
export function accountSettingsHomePath(
  groups: AccountSettingsGroup[],
): string | null {
  const link = groups[0]?.links[0]
  return link ? `/${link.fullPath}` : null
}
