import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { App } from 'antd'

import { isApiError } from '@shared/api'
import { getToken } from '@shared/auth/token'

import { deleteMyPreferences, listMyPreferences, setMyPreference } from '../api/preferenceApi'
import { PREFERENCE_CLIENT_WEB } from '../constants'
import type { JsonValue, UserPreference } from '../types'

export interface UseUserPreferenceOptions<T> {
  /** 前端约定的命名空间（如 `iam.user-list`）。 */
  namespace: string
  /** 前端约定的 key（如 `pageSize`）。 */
  key: string
  /** 未设置 / 读取失败 / 解析失败时的回退默认值。 */
  defaultValue: T
  /** 端标识，默认 `PREFERENCE_CLIENT_WEB`；跨端共享 key 传约定共享值。 */
  client?: string
  /** 解析 / 校验存储值（schema 演进容错）；抛错或返回 undefined 时回退 default。 */
  parse?: (value: JsonValue) => T
}

export interface UseUserPreferenceResult<T> {
  /** 有效值：覆盖值 > 默认值。 */
  value: T
  /** 偏好列表是否已加载完成（加载前返回默认值）。 */
  isLoaded: boolean
  /** 是否存在显式覆盖值（含无法解析的失效值）。 */
  isOverridden: boolean
  /** 是否正在保存。 */
  isSaving: boolean
  /** 写入覆盖值（乐观更新；失败回滚并保持原值）。 */
  setValue: (value: T) => void
  /** 物理删除覆盖值，回到默认（乐观更新）。 */
  reset: () => void
}

/**
 * 用户纯呈现偏好：后端哑 KV + 前端默认 / 回退。
 *
 * - 只存显式改过的覆盖值；未设置不写库，`reset` 删行回默认。
 * - 同一 `(client, namespace)` 的查询在组件间共享缓存；一个组件写入会同步到其他组件。
 * - T 需可 JSON 序列化；提供 `parse` 时可校验 / 兼容旧值，失败自动回退 `defaultValue`。
 * - **偏好是每用户有界缓存（500 条）：新增 key 超限时后端会淘汰最久未更新的覆盖值，
 *   静默回默认值**——不要用它存必须长期存在 / 参与业务判断的数据（归模块 typed 设置）。
 * - key 粒度 = 一个逻辑偏好单元（整体变更 / 重置 / 演进，value 可为对象）；不要一页一个
 *   万能 key（整值 LWW 会丢更新），也别按每个按钮拆得过碎。schema 破坏性变更换新 key /
 *   namespace，旧行自然淘汰，无需单独清理。
 */
export function useUserPreference<T>({
  namespace,
  key,
  defaultValue,
  client = PREFERENCE_CLIENT_WEB,
  parse,
}: UseUserPreferenceOptions<T>): UseUserPreferenceResult<T> {
  const queryClient = useQueryClient()
  const { message } = App.useApp()
  const queryKey = ['me', 'preferences', client, namespace] as const

  const query = useQuery({
    queryKey,
    queryFn: () => listMyPreferences({ client, namespace }),
    enabled: getToken() !== null,
    staleTime: 5 * 60_000,
  })

  const entry = query.data?.find((item) => item.key === key)
  let value = defaultValue
  if (entry) {
    try {
      const parsed = parse ? parse(entry.value) : (entry.value as T)
      value = parsed === undefined ? defaultValue : parsed
    } catch {
      value = defaultValue
    }
  }

  const handleMutationError = (
    error: unknown,
    onMutateResult: { previous?: UserPreference[] } | undefined,
  ) => {
    if (onMutateResult?.previous !== undefined) {
      queryClient.setQueryData(queryKey, onMutateResult.previous)
    }
    message.error(isApiError(error) ? error.message : '保存偏好失败，请重试')
  }

  const setMutation = useMutation({
    mutationFn: (next: T) =>
      setMyPreference({ client, namespace, key, value: next as JsonValue }),
    onMutate: async (next) => {
      await queryClient.cancelQueries({ queryKey })
      const previous = queryClient.getQueryData<UserPreference[]>(queryKey)
      queryClient.setQueryData<UserPreference[]>(queryKey, (current = []) => {
        const now = new Date().toISOString()
        const existing = current.find((item) => item.key === key)
        const updated: UserPreference = {
          client,
          namespace,
          key,
          value: next as JsonValue,
          created_at: existing?.created_at ?? now,
          updated_at: now,
        }
        return existing
          ? current.map((item) => (item.key === key ? updated : item))
          : [...current, updated]
      })
      return { previous }
    },
    onError: (error, _next, onMutateResult) => handleMutationError(error, onMutateResult),
    onSettled: () => queryClient.invalidateQueries({ queryKey }),
  })

  const resetMutation = useMutation({
    mutationFn: () => deleteMyPreferences({ client, namespace, key }),
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey })
      const previous = queryClient.getQueryData<UserPreference[]>(queryKey)
      queryClient.setQueryData<UserPreference[]>(queryKey, (current = []) =>
        current.filter((item) => item.key !== key),
      )
      return { previous }
    },
    onError: (error, _variables, onMutateResult) => handleMutationError(error, onMutateResult),
    onSettled: () => queryClient.invalidateQueries({ queryKey }),
  })

  return {
    value,
    isLoaded: query.isSuccess,
    isOverridden: entry !== undefined,
    isSaving: setMutation.isPending || resetMutation.isPending,
    setValue: setMutation.mutate,
    reset: resetMutation.mutate,
  }
}
