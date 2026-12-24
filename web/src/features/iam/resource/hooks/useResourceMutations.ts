import { useMutation, useQueryClient } from '@tanstack/react-query'
import { App } from 'antd'

import { isApiError } from '@shared/api'

import type { Status } from '../../types'
import {
  createPermission,
  createResource,
  deletePermission,
  deleteResource,
  deleteResources,
  hardDeletePermission,
  hardDeletePermissions,
  hardDeleteResource,
  hardDeleteResources,
  restorePermission,
  restorePermissions,
  restoreResource,
  restoreResources,
  setPermissionStatus,
  setResourceStatus,
  updatePermission,
  updateResource,
} from '../api/resourceApi'
import type {
  CreatePermissionReq,
  CreateResourceReq,
  UpdatePermissionReq,
  UpdateResourceReq,
} from '../types'

/** 批量硬删单次上限（与后端入参一致）；系统残留清理按此分片。 */
const HARD_DELETE_CHUNK_SIZE = 100

async function hardDeleteResourcesInChunks(ids: string[]) {
  for (let start = 0; start < ids.length; start += HARD_DELETE_CHUNK_SIZE) {
    await hardDeleteResources(ids.slice(start, start + HARD_DELETE_CHUNK_SIZE))
  }
}

async function hardDeletePermissionsInChunks(ids: string[]) {
  for (let start = 0; start < ids.length; start += HARD_DELETE_CHUNK_SIZE) {
    await hardDeletePermissions(ids.slice(start, start + HARD_DELETE_CHUNK_SIZE))
  }
}

/** 资源 / 权限写操作用例：成功失效列表与权限树目录缓存，失败提示后端 `message`。 */
export function useResourceMutations() {
  const queryClient = useQueryClient()
  const { message } = App.useApp()

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['resources'] })
    queryClient.invalidateQueries({ queryKey: ['permissions'] })
    queryClient.invalidateQueries({ queryKey: ['resource-catalog'] })
  }
  const onError = (error: unknown) =>
    message.error(isApiError(error) ? error.message : '操作失败，请重试')

  const create = useMutation({
    mutationFn: (body: CreateResourceReq) => createResource(body),
    onSuccess: () => {
      message.success('已创建')
      invalidate()
    },
    onError,
  })

  const update = useMutation({
    mutationFn: ({ id, body }: { id: string; body: UpdateResourceReq }) =>
      updateResource(id, body),
    onSuccess: () => {
      message.success('已保存')
      invalidate()
    },
    onError,
  })

  const setStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: Status }) =>
      setResourceStatus(id, status),
    onSuccess: () => {
      message.success('已更新状态')
      invalidate()
    },
    onError,
  })

  const remove = useMutation({
    mutationFn: (id: string) => deleteResource(id),
    onSuccess: () => {
      message.success('已删除')
      invalidate()
    },
    onError,
  })

  const restore = useMutation({
    mutationFn: (id: string) => restoreResource(id),
    onSuccess: () => {
      message.success('已恢复')
      invalidate()
    },
    onError,
  })

  const hardDelete = useMutation({
    mutationFn: (id: string) => hardDeleteResource(id),
    onSuccess: () => {
      message.success('已彻底删除')
      invalidate()
    },
    onError,
  })

  const batchRemove = useMutation({
    mutationFn: (ids: string[]) => deleteResources(ids),
    onSuccess: (_, ids) => {
      message.success(`已删除 ${ids.length} 个资源`)
      invalidate()
    },
    onError,
  })

  const batchRestore = useMutation({
    mutationFn: (ids: string[]) => restoreResources(ids),
    onSuccess: (_, ids) => {
      message.success(`已恢复 ${ids.length} 个资源`)
      invalidate()
    },
    onError,
  })

  const batchHardDelete = useMutation({
    mutationFn: (ids: string[]) => hardDeleteResources(ids),
    onSuccess: (_, ids) => {
      message.success(`已彻底删除 ${ids.length} 个资源`)
      invalidate()
    },
    onError,
  })

  const createPerm = useMutation({
    mutationFn: (body: CreatePermissionReq) => createPermission(body),
    onSuccess: () => {
      message.success('已创建权限')
      invalidate()
    },
    onError,
  })

  const updatePerm = useMutation({
    mutationFn: ({ id, body }: { id: string; body: UpdatePermissionReq }) =>
      updatePermission(id, body),
    onSuccess: () => {
      message.success('已保存')
      invalidate()
    },
    onError,
  })

  const setPermStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: Status }) =>
      setPermissionStatus(id, status),
    onSuccess: () => {
      message.success('已更新状态')
      invalidate()
    },
    onError,
  })

  const removePerm = useMutation({
    mutationFn: (id: string) => deletePermission(id),
    onSuccess: () => {
      message.success('已删除')
      invalidate()
    },
    onError,
  })

  const restorePerm = useMutation({
    mutationFn: (id: string) => restorePermission(id),
    onSuccess: () => {
      message.success('已恢复')
      invalidate()
    },
    onError,
  })

  const hardDeletePerm = useMutation({
    mutationFn: (id: string) => hardDeletePermission(id),
    onSuccess: () => {
      message.success('已彻底删除')
      invalidate()
    },
    onError,
  })

  const batchRestorePerm = useMutation({
    mutationFn: (ids: string[]) => restorePermissions(ids),
    onSuccess: (_, ids) => {
      message.success(`已恢复 ${ids.length} 个权限`)
      invalidate()
    },
    onError,
  })

  const batchHardDeletePerm = useMutation({
    mutationFn: (ids: string[]) => hardDeletePermissions(ids),
    onSuccess: (_, ids) => {
      message.success(`已彻底删除 ${ids.length} 个权限`)
      invalidate()
    },
    onError,
  })

  // 对账留下的 SYSTEM 墓碑：一次清理全部（按 100 分片），只成功提示一次
  // 分片清理：中途失败时前面的分片已提交，失败也要刷新，便于重试剩余部分
  const cleanupSystemResources = useMutation({
    mutationFn: (ids: string[]) => hardDeleteResourcesInChunks(ids),
    onSuccess: (_, ids) => {
      message.success(`已清理 ${ids.length} 个系统残留资源`)
      invalidate()
    },
    onError: (error) => {
      invalidate()
      onError(error)
    },
  })

  const cleanupSystemPermissions = useMutation({
    mutationFn: (ids: string[]) => hardDeletePermissionsInChunks(ids),
    onSuccess: (_, ids) => {
      message.success(`已清理 ${ids.length} 个系统残留权限`)
      invalidate()
    },
    onError: (error) => {
      invalidate()
      onError(error)
    },
  })

  return {
    create,
    update,
    setStatus,
    remove,
    restore,
    hardDelete,
    batchRemove,
    batchRestore,
    batchHardDelete,
    createPerm,
    updatePerm,
    setPermStatus,
    removePerm,
    restorePerm,
    hardDeletePerm,
    batchRestorePerm,
    batchHardDeletePerm,
    cleanupSystemResources,
    cleanupSystemPermissions,
  }
}
