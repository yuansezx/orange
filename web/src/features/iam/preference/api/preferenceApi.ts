import { del, get, put } from '@shared/api'

import type {
  DeleteMyPreferencesQuery,
  GetMyPreferencesQuery,
  SetMyPreferenceReq,
  UserPreference,
} from '../types'

const BASE = '/api/iam/users/me/preferences'

export function listMyPreferences(params?: GetMyPreferencesQuery): Promise<UserPreference[]> {
  return get<UserPreference[]>(BASE, params)
}

/** 按 (client, namespace, key) upsert（last-write-wins）。 */
export function setMyPreference(body: SetMyPreferenceReq): Promise<UserPreference> {
  return put<UserPreference>(BASE, body)
}

/** 按条件物理删除（reset 回默认）；按 key 删除时必须同时传 namespace。 */
export function deleteMyPreferences(params: DeleteMyPreferencesQuery): Promise<void> {
  return del<void>(BASE, { params })
}
