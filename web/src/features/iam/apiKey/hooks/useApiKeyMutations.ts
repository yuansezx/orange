import { useMutation, useQueryClient } from '@tanstack/react-query'
import { App } from 'antd'

import { isApiError } from '@shared/api'

import {
  createApiKey,
  deleteAdminApiKey,
  deleteAdminApiKeys,
  deleteMyApiKey,
  deleteMyApiKeys,
  hardDeleteAdminApiKey,
  hardDeleteAdminApiKeys,
  restoreAdminApiKey,
  restoreAdminApiKeys,
  restoreMyApiKey,
  restoreMyApiKeys,
  revokeAdminApiKey,
  revokeAdminApiKeys,
  revokeMyApiKey,
  revokeMyApiKeys,
  setAdminApiKeyStatus,
  setMyApiKeyStatus,
  updateApiKey,
} from '../api/apiKeyApi'
import type { ApiKey, CreateApiKeyReq, UpdateApiKeyReq } from '../types'

type Actor = { admin?: boolean }

/** API Key 写操作：成功失效自助/管理列表，失败提示后端 `message`。 */
export function useApiKeyMutations() {
  const queryClient = useQueryClient()
  const { message } = App.useApp()

  const invalidateLists = () => {
    queryClient.invalidateQueries({ queryKey: ['me', 'api-keys'] })
    queryClient.invalidateQueries({ queryKey: ['admin', 'api-keys'] })
  }
  const onError = (error: unknown) =>
    message.error(isApiError(error) ? error.message : '操作失败，请重试')

  const create = useMutation({
    mutationFn: (body: CreateApiKeyReq) => createApiKey(body),
    onSuccess: () => {
      message.success('已创建')
      invalidateLists()
    },
    onError,
  })

  const update = useMutation({
    mutationFn: ({ id, body }: { id: string; body: UpdateApiKeyReq }) => updateApiKey(id, body),
    onSuccess: () => {
      message.success('已保存')
      invalidateLists()
    },
    onError,
  })

  const setStatus = useMutation({
    mutationFn: ({ id, status, admin }: { id: string; status: ApiKey['status'] } & Actor) =>
      admin ? setAdminApiKeyStatus(id, status) : setMyApiKeyStatus(id, status),
    onSuccess: () => {
      message.success('已更新状态')
      invalidateLists()
    },
    onError,
  })

  const revoke = useMutation({
    mutationFn: ({ id, admin }: { id: string } & Actor) =>
      admin ? revokeAdminApiKey(id) : revokeMyApiKey(id),
    onSuccess: () => {
      message.success('已吊销')
      invalidateLists()
    },
    onError,
  })

  const batchRevoke = useMutation({
    mutationFn: ({ ids, admin }: { ids: string[] } & Actor) =>
      admin ? revokeAdminApiKeys(ids) : revokeMyApiKeys(ids),
    onSuccess: (_, { ids }) => {
      message.success(`已吊销 ${ids.length} 个 API Key`)
      invalidateLists()
    },
    onError,
  })

  const remove = useMutation({
    mutationFn: ({ id, admin }: { id: string } & Actor) =>
      admin ? deleteAdminApiKey(id) : deleteMyApiKey(id),
    onSuccess: () => {
      message.success('已删除')
      invalidateLists()
    },
    onError,
  })

  const batchRemove = useMutation({
    mutationFn: ({ ids, admin }: { ids: string[] } & Actor) =>
      admin ? deleteAdminApiKeys(ids) : deleteMyApiKeys(ids),
    onSuccess: (_, { ids }) => {
      message.success(`已删除 ${ids.length} 个 API Key`)
      invalidateLists()
    },
    onError,
  })

  const restore = useMutation({
    mutationFn: ({ id, admin }: { id: string } & Actor) =>
      admin ? restoreAdminApiKey(id) : restoreMyApiKey(id),
    onSuccess: () => {
      message.success('已恢复')
      invalidateLists()
    },
    onError,
  })

  const batchRestore = useMutation({
    mutationFn: ({ ids, admin }: { ids: string[] } & Actor) =>
      admin ? restoreAdminApiKeys(ids) : restoreMyApiKeys(ids),
    onSuccess: (_, { ids }) => {
      message.success(`已恢复 ${ids.length} 个 API Key`)
      invalidateLists()
    },
    onError,
  })

  const hardDelete = useMutation({
    mutationFn: (id: string) => hardDeleteAdminApiKey(id),
    onSuccess: () => {
      message.success('已彻底删除')
      invalidateLists()
    },
    onError,
  })

  const batchHardDelete = useMutation({
    mutationFn: (ids: string[]) => hardDeleteAdminApiKeys(ids),
    onSuccess: (_, ids) => {
      message.success(`已彻底删除 ${ids.length} 个 API Key`)
      invalidateLists()
    },
    onError,
  })

  return {
    create, update, setStatus,
    revoke, batchRevoke,
    remove, batchRemove,
    restore, batchRestore,
    hardDelete, batchHardDelete,
  }
}
