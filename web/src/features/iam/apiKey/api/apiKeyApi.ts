import { del, get, post, put } from '@shared/api'

import type {
  ApiKey,
  ApiKeyAdmin,
  ApiKeyCreated,
  CreateApiKeyReq,
  GetAdminApiKeysQuery,
  RecyclePolicy,
  ScopeCandidate,
  UpdateApiKeyReq,
} from '../types'

const SELF = '/api/iam/users/me/api-keys'
const ADMIN = '/api/iam/admin/api-keys'

export function listMyApiKeys(deleted = false): Promise<ApiKey[]> {
  return get<ApiKey[]>(SELF, { deleted })
}

export function getRecyclePolicy(): Promise<RecyclePolicy> {
  return get<RecyclePolicy>(`${SELF}/recycle-policy`)
}

export function getScopeCandidates(): Promise<ScopeCandidate[]> {
  return get<ScopeCandidate[]>(`${SELF}/scope-candidates`)
}

export function createApiKey(body: CreateApiKeyReq): Promise<ApiKeyCreated> {
  return post<ApiKeyCreated>(SELF, body)
}

export function updateApiKey(id: string, body: UpdateApiKeyReq): Promise<ApiKey> {
  return put<ApiKey>(`${SELF}/${id}`, body)
}

export function setMyApiKeyStatus(id: string, status: ApiKey['status']): Promise<ApiKey> {
  return put<ApiKey>(`${SELF}/${id}/status`, { status })
}

/** 吊销：凭据失效、记录保留，不可恢复为可用。 */
export function revokeMyApiKey(id: string): Promise<void> {
  return post<void>(`${SELF}/${id}/revoke`)
}

export function revokeMyApiKeys(ids: string[]): Promise<void> {
  return post<void>(`${SELF}/revoke`, { api_key_ids: ids })
}

/** 软删：进回收站，可恢复。 */
export function deleteMyApiKey(id: string): Promise<void> {
  return del<void>(`${SELF}/${id}`)
}

export function deleteMyApiKeys(ids: string[]): Promise<void> {
  return del<void>(SELF, { data: { api_key_ids: ids } })
}

/** 恢复软删记录。 */
export function restoreMyApiKey(id: string): Promise<void> {
  return post<void>(`${SELF}/${id}/restore`)
}

export function restoreMyApiKeys(ids: string[]): Promise<void> {
  return post<void>(`${SELF}/restore`, { api_key_ids: ids })
}

export function listAdminApiKeys(query: GetAdminApiKeysQuery): Promise<ApiKeyAdmin[]> {
  return get<ApiKeyAdmin[]>(ADMIN, query)
}

export function setAdminApiKeyStatus(id: string, status: ApiKey['status']): Promise<ApiKeyAdmin> {
  return put<ApiKeyAdmin>(`${ADMIN}/${id}/status`, { status })
}

export function revokeAdminApiKey(id: string): Promise<void> {
  return post<void>(`${ADMIN}/${id}/revoke`)
}

export function revokeAdminApiKeys(ids: string[]): Promise<void> {
  return post<void>(`${ADMIN}/revoke`, { api_key_ids: ids })
}

export function deleteAdminApiKey(id: string): Promise<void> {
  return del<void>(`${ADMIN}/${id}`)
}

export function deleteAdminApiKeys(ids: string[]): Promise<void> {
  return del<void>(ADMIN, { data: { api_key_ids: ids } })
}

export function restoreAdminApiKey(id: string): Promise<void> {
  return post<void>(`${ADMIN}/${id}/restore`)
}

export function restoreAdminApiKeys(ids: string[]): Promise<void> {
  return post<void>(`${ADMIN}/restore`, { api_key_ids: ids })
}

/** 彻底删除：任意状态可直接物理删除。 */
export function hardDeleteAdminApiKey(id: string): Promise<void> {
  return del<void>(`${ADMIN}/${id}/hard-delete`)
}

export function hardDeleteAdminApiKeys(ids: string[]): Promise<void> {
  return del<void>(`${ADMIN}/hard-delete`, { data: { api_key_ids: ids } })
}
