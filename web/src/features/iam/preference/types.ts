export type JsonPrimitive = string | number | boolean | null
export type JsonValue = JsonPrimitive | JsonValue[] | { [key: string]: JsonValue }

/** 用户纯呈现偏好的一条显式覆盖值（后端哑 KV，仅按 key 存取）。 */
export interface UserPreference {
  client: string
  namespace: string
  key: string
  value: JsonValue
  created_at: string
  updated_at: string
}

export interface SetMyPreferenceReq {
  client: string
  namespace: string
  key: string
  value: JsonValue
}

export interface GetMyPreferencesQuery {
  client?: string
  namespace?: string
}

export interface DeleteMyPreferencesQuery {
  client?: string
  namespace?: string
  key?: string
}
