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
  GetGroupResourcesQuery,
  GetGroupsQuery,
  RelationSide,
  RequestView,
} from './types'

export function useGroups(query: GetGroupsQuery) {
  return useQuery({
    queryKey: ['collab', 'groups', query],
    queryFn: () => api.listGroups(query),
    placeholderData: keepPreviousData,
  })
}

export function useGroup(groupId?: string) {
  return useQuery({
    queryKey: ['collab', 'group', groupId],
    queryFn: () => api.getGroup(groupId!),
    enabled: Boolean(groupId),
  })
}

export function useMembers(groupId?: string) {
  return useQuery({
    queryKey: ['collab', 'members', groupId],
    queryFn: () => api.getMembers(groupId!),
    enabled: Boolean(groupId),
  })
}

export function useGroupResources(groupId: string, query: GetGroupResourcesQuery) {
  return useQuery({
    queryKey: ['collab', 'group-resources', groupId, query],
    queryFn: () => api.listGroupResources(groupId, query),
  })
}

export function useRelations(groupId: string, side: RelationSide) {
  return useQuery({
    queryKey: ['collab', 'relations', groupId, side],
    queryFn: () => api.getRelations(groupId, side),
  })
}

export function useRequests(groupId: string, view: RequestView) {
  return useQuery({
    queryKey: ['collab', 'requests', groupId, view],
    queryFn: () => api.getRequests(groupId, view),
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

interface MutationOptions<TData, TVars> {
  successMessage?: string
  onSuccess?: (data: TData, vars: TVars) => void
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
      if (options.successMessage) message.success(options.successMessage)
      options.onSuccess?.(data, vars)
    },
    onError: (error) => {
      message.error(error instanceof ApiError ? error.message : '操作失败')
    },
  })
}
