/** 协作组相关类型（对齐 /api/collaboration 的 OpenAPI 契约）。 */

export type GroupOwnerKind = 'user' | 'group'
export type GroupRole = 'owner' | 'manager' | 'member' | 'guest'
/** 参与关系可授予的角色上限（owner 只能由 Group.owner 表达；guest 只读）。 */
export type GrantableRole = 'manager' | 'member' | 'guest'
/** 直接成员可授予的角色（guest = 只读访客）。 */
export type MemberRole = 'manager' | 'member' | 'guest'
export type GroupStatus = 'active' | 'archived'
/** 组对外加入方式（与 searchable 正交）。 */
export type JoinMode = 'disabled' | 'approval' | 'direct'
export type JoinRequestStatus =
  | 'pending'
  | 'accepted'
  | 'rejected'
  | 'cancelled'
  | 'invalidated'
export type JoinOutcome = 'joined' | 'pending' | 'already_member'
export type GroupSortField = 'name' | 'created_at' | 'updated_at'
export type SortOrder = 'asc' | 'desc'
export type RelationSide = 'outgoing' | 'incoming'
export type RequestDirection = 'invite' | 'apply'
export type RequestStatus =
  | 'pending'
  | 'returned'
  | 'accepted'
  | 'rejected'
  | 'cancelled'
  | 'invalidated'
export type RequestView = 'inbox' | 'outbox' | 'all'

export interface UserRef {
  id: string
  username: string
  nickname: string
  avatar_url?: string | null
}

export interface GroupOwner {
  kind: GroupOwnerKind
  id: string
  name: string | null
  avatar_url?: string | null
}

export interface Group {
  id: string
  name: string
  description: string | null
  owner: GroupOwner
  status: GroupStatus
  searchable: boolean
  join_mode: JoinMode
  my_role: GroupRole | null
  created_at: string
  updated_at: string | null
  deleted_at: string | null
}

/** 组公开精简信息（发现列表 / preview 共用）。 */
export interface GroupPreview {
  id: string
  name: string
  description: string | null
  owner: GroupOwner
  status: GroupStatus
  member_count: number
  join_mode: JoinMode
  is_member: boolean
  has_pending_request: boolean
}

export interface GroupJoinRequest {
  id: string
  group_id: string
  group: GroupRef | null
  user_id: string
  applicant: UserRef | null
  message: string | null
  status: JoinRequestStatus
  invalid_reason: string | null
  resolved_at: string | null
  resolved_by: string | null
  created_at: string
  updated_at: string | null
}

export interface JoinGroupResult {
  status: JoinOutcome
  request: GroupJoinRequest | null
}

export interface GroupRef {
  id: string
  name: string
}

/** 自定义 workspace 布局经 Outlet context 传给页面的当前页组列表与基础路径。 */
export interface CollabWorkspaceContext {
  groups: Group[]
  basePath: string
}

export interface GroupMember {
  id: string
  group_id: string
  user_id: string
  role: MemberRole
  user: UserRef | null
  created_at: string
  updated_at: string | null
}

export interface GroupMemberList {
  group_id: string
  owner: GroupOwner
  members: GroupMember[]
}

export interface GroupRelation {
  id: string
  source_group_id: string
  target_group_id: string
  role: GrantableRole
  source: GroupRef | null
  target: GroupRef | null
  created_at: string
  updated_at: string | null
}

export interface GroupRelationRequest {
  id: string
  source_group_id: string
  target_group_id: string
  source: GroupRef | null
  target: GroupRef | null
  direction: RequestDirection
  initiator_group_id: string
  approver_group_id: string
  proposed_role: GrantableRole
  description: string | null
  status: RequestStatus
  /** 发起者同时具备两侧 authority，发起即通过（区别于人工审批）。 */
  auto_approved: boolean
  return_reason: string | null
  returned_at: string | null
  returned_by: string | null
  invalid_reason: string | null
  resolved_at: string | null
  resolved_by: string | null
  requested_by: string
  requester: UserRef | null
  created_at: string
  updated_at: string | null
  deleted_at: string | null
}

export interface GroupResourceSummaryItem {
  module_code: string
  count: number
}

export interface GroupResourceSummary {
  total: number
  modules: GroupResourceSummaryItem[]
}

export interface GetGroupsQuery {
  page?: number
  page_size?: number
  keyword?: string
  status?: GroupStatus
  sort_by?: GroupSortField
  order?: SortOrder
}

/** 管理侧组列表：不限可见范围；`deleted=true` 看回收站。 */
export interface GetAdminGroupsQuery {
  page?: number
  page_size?: number
  keyword?: string
  status?: GroupStatus
  owner_kind?: GroupOwnerKind
  owner_id?: string
  deleted?: boolean
  sort_by?: GroupSortField
  order?: SortOrder
}

export interface CreateGroupBody {
  name: string
  description?: string | null
}

export interface UpdateGroupBody {
  name?: string | null
  description?: string | null
}

export interface UpdateAccessPolicyBody {
  searchable: boolean
  join_mode: JoinMode
}

export interface JoinGroupBody {
  message?: string | null
}

export interface GetDiscoverGroupsQuery {
  page?: number
  page_size?: number
  keyword?: string
}

export interface GetJoinRequestsQuery {
  status?: JoinRequestStatus
}

export interface TransferOwnerBody {
  owner_kind: GroupOwnerKind
  owner_id: string
}

export interface AddMemberBody {
  user_id: string
  role: MemberRole
}

export interface AddRelationBody {
  target_group_id: string
  role: GrantableRole
}

export interface CreateRequestBody {
  source_group_id: string
  target_group_id: string
  direction: RequestDirection
  proposed_role: GrantableRole
  description?: string | null
}

export interface ChangeMaterialBody {
  description: string | null
  proposed_role: GrantableRole
}

export interface IamUserItem {
  id: string
  username: string
  nickname: string
}
