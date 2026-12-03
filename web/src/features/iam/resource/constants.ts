import type { PermissionSurface } from '../types'
import type { SourceType } from './types'

/** 来源 → 中文（对齐后端 `SourceTypeEnum`）。 */
export const SOURCE_LABELS: Record<SourceType, string> = {
  system: '系统',
  custom: '自定义',
}

/** 来源 → **antd** Tag 预设色；移动端就近映射。 */
export const SOURCE_COLORS: Record<SourceType, string> = {
  system: 'blue',
  custom: 'green',
}

/** 权限所属的面 → 中文；null = 未标注。 */
export const SURFACE_LABELS: Record<'admin' | 'user', string> = {
  admin: '管理',
  user: '用户',
}

export const SURFACE_PLACEHOLDER = '未标注'

export function surfaceLabel(surface: PermissionSurface): string {
  return surface ? SURFACE_LABELS[surface] : SURFACE_PLACEHOLDER
}
