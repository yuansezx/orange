import { useMutation, useQueryClient } from '@tanstack/react-query'
import { App } from 'antd'

import { isApiError } from '@shared/api'

import {
  createUser,
  deleteUser,
  deleteUsers,
  hardDeleteUser,
  hardDeleteUsers,
  patchUserRoles,
  resetUserPassword,
  restoreUser,
  restoreUsers,
  setUserStatus,
  updateUser,
} from '../api/userApi'
import type { CreateUserReq, PatchUserRolesReq, UpdateUserReq, UserStatus } from '../types'

/** 用户写操作用例：成功失效列表 / 详情 / 下拉目录缓存，失败提示后端 `message`。 */
export function useUserMutations() {
  const queryClient = useQueryClient()
  const { message } = App.useApp()

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['users'] })
    queryClient.invalidateQueries({ queryKey: ['user-detail'] })
    queryClient.invalidateQueries({ queryKey: ['user-directory'] })
    queryClient.invalidateQueries({ queryKey: ['role-users'] })
    queryClient.invalidateQueries({ queryKey: ['role-candidates'] })
    queryClient.invalidateQueries({ queryKey: ['role-members'] })
  }
  const onError = (error: unknown) =>
    message.error(isApiError(error) ? error.message : '操作失败，请重试')

  const create = useMutation({
    mutationFn: (body: CreateUserReq) => createUser(body),
    onSuccess: () => {
      message.success('已创建')
      invalidate()
    },
    onError,
  })

  const update = useMutation({
    mutationFn: ({ id, body }: { id: string; body: UpdateUserReq }) => updateUser(id, body),
    onSuccess: () => {
      message.success('已保存')
      invalidate()
    },
    onError,
  })

  const patchRoles = useMutation({
    mutationFn: ({ id, body }: { id: string; body: PatchUserRolesReq }) => patchUserRoles(id, body),
    onSuccess: () => {
      message.success('已保存')
      invalidate()
    },
    onError,
  })

  const remove = useMutation({
    mutationFn: (id: string) => deleteUser(id),
    onSuccess: () => {
      message.success('已删除')
      invalidate()
    },
    onError,
  })

  const resetPassword = useMutation({
    mutationFn: ({ id, password }: { id: string; password?: string }) =>
      resetUserPassword(id, password),
    onSuccess: () => {
      message.success('已重置密码')
      invalidate()
    },
    onError,
  })

  const setStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: UserStatus }) =>
      setUserStatus(id, status),
    onSuccess: () => {
      message.success('已更新状态')
      invalidate()
    },
    onError,
  })

  const restore = useMutation({
    mutationFn: (id: string) => restoreUser(id),
    onSuccess: () => {
      message.success('已恢复')
      invalidate()
    },
    onError,
  })

  const hardDelete = useMutation({
    mutationFn: (id: string) => hardDeleteUser(id),
    onSuccess: () => {
      message.success('已彻底删除')
      invalidate()
    },
    onError,
  })

  const batchRemove = useMutation({
    mutationFn: (ids: string[]) => deleteUsers(ids),
    onSuccess: (_, ids) => {
      message.success(`已删除 ${ids.length} 个用户`)
      invalidate()
    },
    onError,
  })

  const batchRestore = useMutation({
    mutationFn: (ids: string[]) => restoreUsers(ids),
    onSuccess: (_, ids) => {
      message.success(`已恢复 ${ids.length} 个用户`)
      invalidate()
    },
    onError,
  })

  const batchHardDelete = useMutation({
    mutationFn: (ids: string[]) => hardDeleteUsers(ids),
    onSuccess: (_, ids) => {
      message.success(`已彻底删除 ${ids.length} 个用户`)
      invalidate()
    },
    onError,
  })

  return {
    create, update, patchRoles, remove, setStatus, restore, hardDelete, resetPassword,
    batchRemove, batchRestore, batchHardDelete,
  }
}
