import { useQuery } from '@tanstack/react-query'

import {
  getRecyclePolicy,
  getScopeCandidates,
  listAdminApiKeys,
  listMyApiKeys,
} from '../api/apiKeyApi'
import type { GetAdminApiKeysQuery } from '../types'

export function useMyApiKeys(deleted = false) {
  return useQuery({
    queryKey: ['me', 'api-keys', { deleted }],
    queryFn: () => listMyApiKeys(deleted),
  })
}

/** 用户侧回收站展示期限；进入回收站时展示「保留期 N 天」。 */
export function useRecyclePolicy(enabled = true) {
  return useQuery({
    queryKey: ['me', 'api-key-recycle-policy'],
    queryFn: getRecyclePolicy,
    staleTime: 5 * 60_000,
    enabled,
  })
}

export function useScopeCandidates() {
  return useQuery({
    queryKey: ['me', 'api-key-scope-candidates'],
    queryFn: getScopeCandidates,
    staleTime: 5 * 60_000,
  })
}

export function useAdminApiKeys(query: GetAdminApiKeysQuery) {
  return useQuery({
    queryKey: ['admin', 'api-keys', query],
    queryFn: () => listAdminApiKeys(query),
  })
}
