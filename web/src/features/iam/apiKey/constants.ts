import type { ApiKeyDataScope, ApiKeyState } from './types'

export const API_KEY_DATA_SCOPE_LABELS: Record<ApiKeyDataScope, string> = {
  all: '全部数据',
  self: '仅本人',
  custom: '自定义部门',
}

/** 派生状态文案：失效 = 已过期 / 已吊销。 */
export const API_KEY_STATE_LABELS: Record<ApiKeyState, string> = {
  active: '有效',
  disabled: '已停用',
  expired: '已过期',
  revoked: '已吊销',
}

export const API_KEY_STATE_COLORS: Record<ApiKeyState, string> = {
  active: 'success',
  disabled: 'default',
  expired: 'warning',
  revoked: 'error',
}

export const API_KEY_STATE_OPTIONS: { label: string; value: ApiKeyState }[] = [
  { label: '有效', value: 'active' },
  { label: '已停用', value: 'disabled' },
  { label: '已过期', value: 'expired' },
  { label: '已吊销', value: 'revoked' },
]

/** 失效状态不可编辑 / 启停 / 吊销，只能删除（或管理侧硬删）。 */
export const isInvalidState = (state: ApiKeyState) =>
  state === 'expired' || state === 'revoked'
