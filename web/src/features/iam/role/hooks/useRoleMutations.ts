import { useMutation, useQueryClient } from '@tanstack/react-query'
import { App } from 'antd'

import { isApiError } from '@shared/api'

import type { Status } from '../../types'
import {
  createRole,
  deleteRole,
  deleteRoles,
  hardDeleteRole,
  hardDeleteRoles,
  patchRoleUsers,
  restoreRole,
  restoreRoles,
  setRoleStatus,
  updateRole,
} from '../api/roleApi'
import type { CreateRoleReq, PatchRoleUsersReq, UpdateRoleReq } from '../types'

/** 角色写操作用例：成功失效角色列表缓存、失败提示后端 `message`。 */
export function useRoleMutations() {
  const queryClient = useQueryClient()
  const { message } = App.useApp()

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['roles'] })
    queryClient.invalidateQueries({ queryKey: ['role-detail'] })
  }
  const onError = (error: unknown) =>
    message.error(isApiError(error) ? error.message : '操作失败，请重试')

  const create = useMutation({
    mutationFn: (body: CreateRoleReq) => createRole(body),
    onSuccess: () => {
      message.success('已创建')
      invalidate()
    },
    onError,
  })

  const update = useMutation({
    mutationFn: ({ id, body }: { id: string; body: UpdateRoleReq }) => updateRole(id, body),
    onSuccess: () => {
      message.success('已保存')
      invalidate()
    },
    onError,
  })

  const patchMembers = useMutation({
    mutationFn: ({ id, body }: { id: string; body: PatchRoleUsersReq }) =>
      patchRoleUsers(id, body),
    onSuccess: () => {
      message.success('已保存')
      queryClient.invalidateQueries({ queryKey: ['role-users'] })
      queryClient.invalidateQueries({ queryKey: ['role-candidates'] })
      queryClient.invalidateQueries({ queryKey: ['role-members'] })
      queryClient.invalidateQueries({ queryKey: ['user-detail'] })
      invalidate()
    },
    onError,
  })

  const remove = useMutation({
    mutationFn: (id: string) => deleteRole(id),
    onSuccess: () => {
      message.success('已删除')
      invalidate()
    },
    onError,
  })

  const setStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: Status }) => setRoleStatus(id, status),
    onSuccess: () => {
      message.success('已更新状态')
      invalidate()
    },
    onError,
  })

  const restore = useMutation({
    mutationFn: (id: string) => restoreRole(id),
    onSuccess: () => {
      message.success('已恢复')
      invalidate()
    },
    onError,
  })

  const hardDelete = useMutation({
    mutationFn: (id: string) => hardDeleteRole(id),
    onSuccess: () => {
      message.success('已彻底删除')
      invalidate()
    },
    onError,
  })

  const batchRemove = useMutation({
    mutationFn: (ids: string[]) => deleteRoles(ids),
    onSuccess: (_, ids) => {
      message.success(`已删除 ${ids.length} 个角色`)
      invalidate()
    },
    onError,
  })

  const batchRestore = useMutation({
    mutationFn: (ids: string[]) => restoreRoles(ids),
    onSuccess: (_, ids) => {
      message.success(`已恢复 ${ids.length} 个角色`)
      invalidate()
    },
    onError,
  })

  const batchHardDelete = useMutation({
    mutationFn: (ids: string[]) => hardDeleteRoles(ids),
    onSuccess: (_, ids) => {
      message.success(`已彻底删除 ${ids.length} 个角色`)
      invalidate()
    },
    onError,
  })

  return {
    create, update, patchMembers, remove, setStatus, restore, hardDelete,
    batchRemove, batchRestore, batchHardDelete,
  }
}
