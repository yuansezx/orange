import type {
  GrantableRole,
  GroupRole,
  GroupStatus,
  JoinMode,
  JoinRequestStatus,
  MemberRole,
  RelationSide,
  RequestDirection,
  RequestStatus,
  RequestView,
} from './types'

export const GROUP_ROLE_LABEL: Record<GroupRole, string> = {
  owner: '群主',
  manager: '管理员',
  member: '成员',
  guest: '访客',
}

export const GROUP_ROLE_COLOR: Record<GroupRole, string> = {
  owner: 'gold',
  manager: 'blue',
  member: 'default',
  guest: 'default',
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
  outgoing: '本组加入的组',
  incoming: '加入本组的组',
}

export const GRANTABLE_ROLE_OPTIONS: { value: GrantableRole; label: string }[] = [
  { value: 'manager', label: '管理员' },
  { value: 'member', label: '成员' },
  { value: 'guest', label: '只读访客' },
]

/** 直接成员角色（含只读访客）；参与关系用上面的 GRANTABLE_ROLE_OPTIONS。 */
export const MEMBER_ROLE_OPTIONS: { value: MemberRole; label: string }[] = [
  { value: 'manager', label: '管理员' },
  { value: 'member', label: '成员' },
  { value: 'guest', label: '访客' },
]

export const JOIN_MODE_LABEL: Record<JoinMode, string> = {
  disabled: '不开放加入',
  approval: '需审批',
  direct: '可直接加入',
}

export const JOIN_MODE_COLOR: Record<JoinMode, string> = {
  disabled: 'default',
  approval: 'gold',
  direct: 'green',
}

export const JOIN_MODE_OPTIONS: { value: JoinMode; label: string; hint: string }[] = [
  { value: 'disabled', label: '不开放加入', hint: '只能由管理员直接添加成员（默认）' },
  { value: 'approval', label: '需要审批', hint: '用户提交申请，管理员通过后加入' },
  { value: 'direct', label: '可直接加入', hint: '用户点击即可加入成为成员' },
]

export const JOIN_REQUEST_STATUS_LABEL: Record<JoinRequestStatus, string> = {
  pending: '待审批',
  accepted: '已通过',
  rejected: '已拒绝',
  cancelled: '已取消',
  invalidated: '已失效',
}

export const JOIN_REQUEST_STATUS_COLOR: Record<JoinRequestStatus, string> = {
  pending: 'gold',
  accepted: 'green',
  rejected: 'red',
  cancelled: 'default',
  invalidated: 'default',
}
