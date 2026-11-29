import type {
  GrantableRole,
  GroupRole,
  GroupStatus,
  RelationSide,
  RequestDirection,
  RequestStatus,
  RequestView,
} from './types'

export const GROUP_ROLE_LABEL: Record<GroupRole, string> = {
  owner: 'Owner',
  manager: 'Manager',
  member: 'Member',
}

export const GROUP_ROLE_COLOR: Record<GroupRole, string> = {
  owner: 'gold',
  manager: 'blue',
  member: 'default',
}

export const GROUP_STATUS_LABEL: Record<GroupStatus, string> = {
  active: '活跃',
  archived: '已归档',
}

export const GROUP_STATUS_COLOR: Record<GroupStatus, string> = {
  active: 'green',
  archived: 'orange',
}

export const REQUEST_STATUS_LABEL: Record<RequestStatus, string> = {
  pending: '待审批',
  returned: '待修改',
  accepted: '已通过',
  rejected: '已拒绝',
  cancelled: '已撤销',
  invalidated: '已失效',
}

export const REQUEST_STATUS_COLOR: Record<RequestStatus, string> = {
  pending: 'gold',
  returned: 'blue',
  accepted: 'green',
  rejected: 'red',
  cancelled: 'default',
  invalidated: 'default',
}

export const REQUEST_DIRECTION_LABEL: Record<RequestDirection, string> = {
  invite: '邀请',
  apply: '申请',
}

export const REQUEST_VIEW_LABEL: Record<RequestView, string> = {
  inbox: '待我处理',
  outbox: '我发起的',
  all: '全部',
}

export const RELATION_SIDE_LABEL: Record<RelationSide, string> = {
  outgoing: '本组参与',
  incoming: '参与本组',
}

export const GRANTABLE_ROLE_OPTIONS: { value: GrantableRole; label: string }[] = [
  { value: 'manager', label: 'Manager' },
  { value: 'member', label: 'Member' },
]

export const REQUEST_DIRECTION_OPTIONS: { value: RequestDirection; label: string }[] = [
  { value: 'invite', label: '邀请（target 邀请 source）' },
  { value: 'apply', label: '申请（source 申请加入 target）' },
]
