import { App } from 'antd'
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import { ApiError } from '@shared/api'

import * as api from './api'
import type {
  GetAdminGroupsQuery,
  GetDiscoverGroupsQuery,
  GetGroupsQuery,
  JoinRequestStatus,
  RelationSide,
  RequestView,
} from './types'

// 授权投影走 outbox + relay，提交后有短暂延迟；刚建组 / 改角色时立即查询可能 403。
// 查询侧对 403 做短重试，等引擎收敛；mutation 不自动重试，避免重复写。
const AUTHZ_LAG_RETRY_LIMIT = 5

function retryAuthorizationLag(failureCount: number, error: Error): boolean {
  return failureCount < AUTHZ_LAG_RETRY_LIMIT
    && error instanceof ApiError
    && error.status === 403
}

const authorizationLagRetryDelay = (attemptIndex: number) =>
  Math.min(200 * 2 ** attemptIndex, 1000)

export function useGroups(query: GetGroupsQuery) {
  return useQuery({
    queryKey: ['collab', 'groups', query],
    queryFn: () => api.listGroups(query),
    placeholderData: keepPreviousData,
  })
}

// ---------------- 管理侧 ----------------

export function useAdminGroups(query: GetAdminGroupsQuery) {
  return useQuery({
    queryKey: ['collab', 'admin-groups', query],
    queryFn: () => api.listAdminGroups(query),
    placeholderData: keepPreviousData,
  })
}

export function useAdminGroup(groupId?: string) {
  return useQuery({
    queryKey: ['collab', 'admin-group', groupId],
    queryFn: () => api.getAdminGroup(groupId!),
    enabled: Boolean(groupId),
  })
}

export function useAdminGroupMembers(groupId?: string) {
  return useQuery({
    queryKey: ['collab', 'admin-group-members', groupId],
    queryFn: () => api.getAdminGroupMembers(groupId!),
    enabled: Boolean(groupId),
  })
}

export function useAdminGroupResourceSummary(groupId?: string) {
  return useQuery({
    queryKey: ['collab', 'admin-group-resource-summary', groupId],
    queryFn: () => api.getAdminGroupResourceSummary(groupId!),
    enabled: Boolean(groupId),
  })
}

export function useGroup(groupId?: string) {
  return useQuery({
    queryKey: ['collab', 'group', groupId],
    queryFn: () => api.getGroup(groupId!),
    enabled: Boolean(groupId),
    retry: retryAuthorizationLag,
    retryDelay: authorizationLagRetryDelay,
  })
}

export function useMembers(groupId?: string) {
  return useQuery({
    queryKey: ['collab', 'members', groupId],
    queryFn: () => api.getMembers(groupId!),
    enabled: Boolean(groupId),
    retry: retryAuthorizationLag,
    retryDelay: authorizationLagRetryDelay,
  })
}

export function useGroupResourceSummary(groupId: string) {
  return useQuery({
    queryKey: ['collab', 'group-resource-summary', groupId],
    queryFn: () => api.getGroupResourceSummary(groupId),
    retry: retryAuthorizationLag,
    retryDelay: authorizationLagRetryDelay,
  })
}

export function useRelations(groupId: string, side: RelationSide) {
  return useQuery({
    queryKey: ['collab', 'relations', groupId, side],
    queryFn: () => api.getRelations(groupId, side),
    retry: retryAuthorizationLag,
    retryDelay: authorizationLagRetryDelay,
  })
}

export function useRequests(groupId: string, view: RequestView) {
  return useQuery({
    queryKey: ['collab', 'requests', groupId, view],
    queryFn: () => api.getRequests(groupId, view),
    retry: retryAuthorizationLag,
    retryDelay: authorizationLagRetryDelay,
  })
}

export function useIamUsers(keyword: string) {
  return useQuery({
    queryKey: ['collab', 'iam-users', keyword],
    queryFn: () => api.searchIamUsers(keyword),
    retry: false,
    staleTime: 30_000,
  })
}

// ---------------- 发现 / 入组申请 ----------------

export function useDiscoverGroups(query: GetDiscoverGroupsQuery) {
  return useQuery({
    queryKey: ['collab', 'discover', query],
    queryFn: () => api.discoverGroups(query),
    placeholderData: keepPreviousData,
  })
}

export function useGroupPreview(groupId?: string) {
  return useQuery({
    queryKey: ['collab', 'group-preview', groupId],
    queryFn: () => api.getGroupPreview(groupId!),
    enabled: Boolean(groupId),
    retry: false,
  })
}

export function useJoinRequests(groupId: string, status?: JoinRequestStatus) {
  return useQuery({
    queryKey: ['collab', 'join-requests', groupId, status],
    queryFn: () => api.listJoinRequests(groupId, status),
    retry: retryAuthorizationLag,
    retryDelay: authorizationLagRetryDelay,
  })
}

export function useMyJoinRequests(status?: JoinRequestStatus) {
  return useQuery({
    queryKey: ['collab', 'my-join-requests', status],
    queryFn: () => api.listMyJoinRequests(status),
    retry: false,
  })
}

interface MutationOptions<TData, TVars> {
  successMessage?: string
  onSuccess?: (data: TData, vars: TVars) => void
}

export function useAdminGroupMutations() {
  const restore = useCollabMutation(
    (groupIds: string[]) => api.restoreGroups(groupIds),
    { successMessage: '已恢复' },
  )
  const hardDelete = useCollabMutation(
    (groupIds: string[]) => api.hardDeleteGroups(groupIds),
    { successMessage: '已彻底删除' },
  )
  return { restore, hardDelete }
}

/** 统一协作域 mutation：成功刷新全部 collab 查询，失败弹后端错误。 */
export function useCollabMutation<TData, TVars = void>(
  mutationFn: (vars: TVars) => Promise<TData>,
  options: MutationOptions<TData, TVars> = {},
) {
  const queryClient = useQueryClient()
  const { message } = App.useApp()
  return useMutation({
    mutationFn,
    onSuccess: (data, vars) => {
      void queryClient.invalidateQueries({ queryKey: ['collab'] })
      // 投影是异步的：再刷一次，等 my_role / 关系 / 资源收敛
      window.setTimeout(() => {
        void queryClient.invalidateQueries({ queryKey: ['collab'] })
      }, 800)
      if (options.successMessage) message.success(options.successMessage)
      options.onSuccess?.(data, vars)
    },
    onError: (error) => {
      message.error(error instanceof ApiError ? error.message : '操作失败')
    },
  })
}
