import { del, get, post, put } from '@shared/api'
import type { PageResult } from '@shared/api'

import type {
  AddMemberBody,
  AddRelationBody,
  ChangeMaterialBody,
  CreateGroupBody,
  CreateRequestBody,
  GetAdminGroupsQuery,
  GetDiscoverGroupsQuery,
  GetGroupsQuery,
  Group,
  GroupJoinRequest,
  GroupMember,
  GroupMemberList,
  GroupPreview,
  GroupRelation,
  GroupRelationRequest,
  GroupResourceSummary,
  IamUserItem,
  JoinGroupBody,
  JoinGroupResult,
  JoinRequestStatus,
  RelationSide,
  RequestView,
  TransferOwnerBody,
  UpdateAccessPolicyBody,
  UpdateGroupBody,
} from './types'

const BASE = '/api/collaboration'
const ADMIN_BASE = `${BASE}/admin/groups`
const groupUrl = (groupId: string) => `${BASE}/groups/${groupId}`
const requestUrl = (requestId: string) => `${BASE}/relation-requests/${requestId}`

export async function listGroups(query: GetGroupsQuery): Promise<PageResult<Group>> {
  const page = await get<PageResult<Group>>(`${BASE}/groups`, query)
  return { ...page, data: page.data ?? [] }
}

export function getGroup(groupId: string): Promise<Group> {
  return get<Group>(groupUrl(groupId))
}

export function createGroup(body: CreateGroupBody): Promise<Group> {
  return post<Group>(`${BASE}/groups`, body)
}

export function updateGroup(groupId: string, body: UpdateGroupBody): Promise<Group> {
  return put<Group>(groupUrl(groupId), body)
}

export function updateAccessPolicy(
  groupId: string,
  body: UpdateAccessPolicyBody,
): Promise<Group> {
  return put<Group>(`${groupUrl(groupId)}/access-policy`, body)
}

// ---------------- 发现 / 入组申请 ----------------

export async function discoverGroups(
  query: GetDiscoverGroupsQuery,
): Promise<PageResult<GroupPreview>> {
  const page = await get<PageResult<GroupPreview>>(`${BASE}/groups/discover`, query)
  return { ...page, data: page.data ?? [] }
}

export function getGroupPreview(groupId: string): Promise<GroupPreview> {
  return get<GroupPreview>(`${groupUrl(groupId)}/preview`)
}

export function joinGroup(
  groupId: string,
  body: JoinGroupBody = {},
): Promise<JoinGroupResult> {
  return post<JoinGroupResult>(`${groupUrl(groupId)}/join`, body)
}

export function listJoinRequests(
  groupId: string,
  status?: JoinRequestStatus,
): Promise<GroupJoinRequest[]> {
  return get<GroupJoinRequest[]>(
    `${groupUrl(groupId)}/join-requests`, status ? { status } : undefined)
}

export function approveJoinRequest(
  groupId: string,
  requestId: string,
): Promise<GroupJoinRequest> {
  return post<GroupJoinRequest>(
    `${groupUrl(groupId)}/join-requests/${requestId}/approve`)
}

export function rejectJoinRequest(
  groupId: string,
  requestId: string,
): Promise<GroupJoinRequest> {
  return post<GroupJoinRequest>(
    `${groupUrl(groupId)}/join-requests/${requestId}/reject`)
}

export function cancelJoinRequest(
  groupId: string,
  requestId: string,
): Promise<GroupJoinRequest> {
  return post<GroupJoinRequest>(
    `${groupUrl(groupId)}/join-requests/${requestId}/cancel`)
}

export function listMyJoinRequests(
  status?: JoinRequestStatus,
): Promise<GroupJoinRequest[]> {
  return get<GroupJoinRequest[]>(
    `${BASE}/groups/join-requests/mine`, status ? { status } : undefined)
}

export function archiveGroup(groupId: string): Promise<Group> {
  return post<Group>(`${groupUrl(groupId)}/archive`)
}

export function unarchiveGroup(groupId: string): Promise<Group> {
  return post<Group>(`${groupUrl(groupId)}/unarchive`)
}

export function transferOwner(groupId: string, body: TransferOwnerBody): Promise<Group> {
  return post<Group>(`${groupUrl(groupId)}/transfer-owner`, body)
}

export function dissolveGroup(groupId: string): Promise<void> {
  return del<void>(groupUrl(groupId))
}

// ---------------- 管理侧 ----------------

export async function listAdminGroups(
  query: GetAdminGroupsQuery,
): Promise<PageResult<Group>> {
  const page = await get<PageResult<Group>>(ADMIN_BASE, query)
  return { ...page, data: page.data ?? [] }
}

export function getAdminGroup(groupId: string): Promise<Group> {
  return get<Group>(`${ADMIN_BASE}/${groupId}`)
}

export function getAdminGroupMembers(groupId: string): Promise<GroupMemberList> {
  return get<GroupMemberList>(`${ADMIN_BASE}/${groupId}/members`)
}

export function getAdminGroupResourceSummary(
  groupId: string,
): Promise<GroupResourceSummary> {
  return get<GroupResourceSummary>(`${ADMIN_BASE}/${groupId}/resources/summary`)
}

export function restoreGroups(groupIds: string[]): Promise<void> {
  return post<void>(`${ADMIN_BASE}/restore`, { group_ids: groupIds })
}

export function hardDeleteGroups(groupIds: string[]): Promise<void> {
  return del<void>(`${ADMIN_BASE}/hard-delete`, { data: { group_ids: groupIds } })
}

export function getMembers(groupId: string): Promise<GroupMemberList> {
  return get<GroupMemberList>(`${groupUrl(groupId)}/members`)
}

export function getGroupResourceSummary(
  groupId: string,
): Promise<GroupResourceSummary> {
  return get<GroupResourceSummary>(`${groupUrl(groupId)}/resources/summary`)
}

export function addMember(groupId: string, body: AddMemberBody): Promise<GroupMember> {
  return post<GroupMember>(`${groupUrl(groupId)}/members`, body)
}

export function changeMemberRole(
  groupId: string,
  userId: string,
  role: AddMemberBody['role'],
): Promise<GroupMember> {
  return put<GroupMember>(`${groupUrl(groupId)}/members/${userId}/role`, { role })
}

export function removeMember(groupId: string, userId: string): Promise<void> {
  return del<void>(`${groupUrl(groupId)}/members/${userId}`)
}

export function leaveGroup(groupId: string): Promise<void> {
  return post<void>(`${groupUrl(groupId)}/leave`)
}

export function getRelations(groupId: string, side: RelationSide): Promise<GroupRelation[]> {
  return get<GroupRelation[]>(`${groupUrl(groupId)}/relations`, { side })
}

export function addRelation(
  groupId: string,
  body: AddRelationBody,
): Promise<GroupRelation> {
  return post<GroupRelation>(`${groupUrl(groupId)}/relations`, body)
}

export function changeRelationRole(
  groupId: string,
  targetGroupId: string,
  role: AddRelationBody['role'],
): Promise<GroupRelation> {
  return put<GroupRelation>(
    `${groupUrl(groupId)}/relations/${targetGroupId}/role`, { role })
}

export function removeRelation(groupId: string, targetGroupId: string): Promise<void> {
  return del<void>(`${groupUrl(groupId)}/relations/${targetGroupId}`)
}

export function getRequests(
  groupId: string,
  view: RequestView,
): Promise<GroupRelationRequest[]> {
  return get<GroupRelationRequest[]>(
    `${groupUrl(groupId)}/relation-requests`, { view })
}

export function getRequest(requestId: string): Promise<GroupRelationRequest> {
  return get<GroupRelationRequest>(requestUrl(requestId))
}

export function createRequest(body: CreateRequestBody): Promise<GroupRelationRequest> {
  return post<GroupRelationRequest>(`${BASE}/relation-requests`, body)
}

export function changeRequestMaterial(
  requestId: string,
  body: ChangeMaterialBody,
): Promise<GroupRelationRequest> {
  return put<GroupRelationRequest>(`${requestUrl(requestId)}/material`, body)
}

export function resubmitRequest(requestId: string): Promise<GroupRelationRequest> {
  return post<GroupRelationRequest>(`${requestUrl(requestId)}/resubmit`)
}

export function cancelRequest(requestId: string): Promise<GroupRelationRequest> {
  return post<GroupRelationRequest>(`${requestUrl(requestId)}/cancel`)
}

export function returnRequest(
  requestId: string,
  reason: string,
): Promise<GroupRelationRequest> {
  return post<GroupRelationRequest>(`${requestUrl(requestId)}/return`, { reason })
}

export function acceptRequest(
  requestId: string,
  grantedRole?: AddRelationBody['role'],
): Promise<GroupRelationRequest> {
  return post<GroupRelationRequest>(`${requestUrl(requestId)}/accept`,
    grantedRole ? { granted_role: grantedRole } : {})
}

export function rejectRequest(requestId: string): Promise<GroupRelationRequest> {
  return post<GroupRelationRequest>(`${requestUrl(requestId)}/reject`)
}

export function deleteRequest(requestId: string): Promise<void> {
  return del<void>(requestUrl(requestId))
}

/** 成员选择器用：iam 用户目录（无权限时由组件降级为手填 ID）。 */
export async function searchIamUsers(keyword: string): Promise<IamUserItem[]> {
  const page = await get<PageResult<IamUserItem>>('/api/iam/users', {
    page: 1,
    page_size: 50,
    keyword: keyword || undefined,
  })
  return page.data ?? []
}
