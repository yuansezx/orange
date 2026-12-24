/**
 * 模块自报资源详情路由。
 *
 * collaboration 的「资源一览」只持有 `(module_code, resource_type, resource_id)`，
 * 详情路径属于前端路由知识：各 feature 在门面加载时注册，页面按引用解析跳转。
 * 未注册的资源只展示名称、不可跳转。
 */
export type ResourceRouteResolver = (resourceId: string) => string

export interface ResourceRouteContribution {
  /** 资源类型展示名（如「任务」）；缺省显示 resource_type。 */
  label?: string
  /** 详情路径；不提供则只显示名称、不可跳转。 */
  route?: ResourceRouteResolver
}

const registry = new Map<string, ResourceRouteContribution>()

const keyOf = (moduleCode: string, resourceType: string) =>
  `${moduleCode}:${resourceType}`

/** 模块在 feature 门面（`features/<module>/index.ts`）加载时调用。 */
export function registerResourceRoute(
  moduleCode: string,
  resourceType: string,
  contribution: ResourceRouteContribution,
): void {
  registry.set(keyOf(moduleCode, resourceType), contribution)
}

export function getResourceRoute(
  moduleCode: string,
  resourceType: string,
): ResourceRouteContribution | undefined {
  return registry.get(keyOf(moduleCode, resourceType))
}

/**
 * 模块级「组内资源列表」路由。
 *
 * 组详情「资源」汇总只按模块聚合，没有 resource_type；模块在此登记
 * 组维度的列表入口（如跳转到本模块按 group 过滤的列表页）。
 */
export interface ModuleGroupRouteContribution {
  /** 模块展示名（如「工具任务」）；缺省显示 module_code。 */
  label?: string
  /** 组内资源列表路径；不提供则不可下钻。 */
  groupListRoute?: (groupId: string) => string
}

const moduleGroupRegistry = new Map<string, ModuleGroupRouteContribution>()

export function registerModuleGroupRoute(
  moduleCode: string,
  contribution: ModuleGroupRouteContribution,
): void {
  moduleGroupRegistry.set(moduleCode, contribution)
}

export function getModuleGroupRoute(
  moduleCode: string,
): ModuleGroupRouteContribution | undefined {
  return moduleGroupRegistry.get(moduleCode)
}
