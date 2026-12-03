import { App, Button } from 'antd'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { usePermission } from '@features/auth'
import { Platform } from '@shared/platform'

import { ResetPasswordModal } from './components/ResetPasswordModal'
import { TemporaryPasswordModal } from './components/TemporaryPasswordModal'
import { UserDetailDrawer } from './components/UserDetailDrawer'
import { UserFormDrawer } from './components/UserFormDrawer'
import { UserRolesDrawer } from './components/UserRolesDrawer'
import { UserToolbar } from './components/UserToolbar'
import { BatchActionBar } from '../components/BatchActionBar'
import { TablePanel } from '../components/TablePanel'
import { UserTable } from './components/desktop/UserTable'
import { UserCardList } from './components/mobile/UserCardList'
import { useUserMutations } from './hooks/useUserMutations'
import { useUsers } from './hooks/useUsers'
import type { SortOrder } from '../types'
import type {
  GetUsersQuery,
  UserFormValues,
  UserListItem,
  UserSortField,
  UserStatus,
  UserType,
} from './types'

interface DialogState {
  open: boolean
  mode: 'create' | 'edit'
  user?: UserListItem
}

/**
 * 【平台模式范例 · 分叉档】
 *
 * 页面**只写一份**：
 *  1. 取数（useUsers）两端共用 —— 业务逻辑不感知设备；
 *  2. 工具栏（UserToolbar）两端共用；
 *  3. 只有「列表渲染」确实不同（桌面表格 / 移动卡片），才用 <Platform> 分叉。
 *
 * 筛选/分页状态放 **URL query**（可分享、刷新不丢）；改动即触发 TanStack Query 重新取数。
 */
export default function UserPage() {
  const [params, setParams] = useSearchParams()
  const [viewingId, setViewingId] = useState<string>()
  const [resetTarget, setResetTarget] = useState<UserListItem | null>(null)
  const [roleTarget, setRoleTarget] = useState<UserListItem | null>(null)
  const [issuedPassword, setIssuedPassword] = useState<{
    username: string
    password: string
  } | null>(null)
  const [dialog, setDialog] = useState<DialogState>({ open: false, mode: 'create' })
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const { modal } = App.useApp()
  const { can, me } = usePermission()
  const canAssignRoles = can('iam:user_role:admin_assign')
  const canManageRoles = canAssignRoles && can('iam:role:admin_read')
  const canDelete = can('iam:user:admin_delete')
  const canRestore = can('iam:user:admin_restore')
  const canHardDelete = can('iam:user:admin_hard_delete')
  const {
    create, update, remove, setStatus, restore, hardDelete, resetPassword,
    batchRemove, batchRestore, batchHardDelete,
  } = useUserMutations()

  const page = Number(params.get('page') ?? '1') || 1
  const pageSize = Number(params.get('page_size') ?? '10') || 10
  const keyword = params.get('keyword') ?? ''
  const status = (params.get('status') as UserStatus | null) ?? undefined
  const userType = (params.get('user_type') as UserType | null) ?? undefined
  const deptId = params.get('dept_id') ?? undefined
  const needChangePasswordParam = params.get('need_change_password')
  const needChangePassword =
    needChangePasswordParam === null ? undefined : needChangePasswordParam === 'true'
  const recycleMode = params.get('deleted') === 'true'
  const sortBy = (params.get('sort_by') as UserSortField | null) ?? 'created_at'
  const order = (params.get('order') as SortOrder | null) ?? 'desc'

  const query: GetUsersQuery = {
    page,
    page_size: pageSize,
    keyword: keyword || undefined,
    status,
    user_type: userType,
    dept_id: deptId,
    need_change_password: needChangePassword,
    deleted: recycleMode || undefined,
    sort_by: sortBy,
    order,
  }
  const { data, isLoading, error, refetch, isFetching } = useUsers(query)
  const users = data?.data ?? []
  // 数据刷新后剔除已不在当前页的选择（如单行删除后），避免批量操作带上过期 id。
  const activeSelectedIds = selectedIds.filter((id) => users.some((user) => user.id === id))

  /** 改筛选/分页：patch 的键即 URL query 参数名；不带 page 的改动回到第 1 页。 */
  const updateQuery = (patch: Record<string, string | undefined>) => {
    // 筛选 / 分页 / 回收站切换后清空选择，避免批量操作作用在不可见的行上。
    setSelectedIds([])
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(patch)) {
      if (value) next.set(key, value)
      else next.delete(key)
    }
    if (!('page' in patch)) next.set('page', '1')
    setParams(next, { replace: true })
  }

  const openCreate = () => setDialog({ open: true, mode: 'create' })
  const openEdit = (user: UserListItem) =>
    setDialog({ open: true, mode: 'edit', user })
  const close = () => setDialog((prev) => ({ ...prev, open: false }))

  const submit = (values: UserFormValues) => {
    const email = values.email?.trim() || null
    const phone = values.phone?.trim() || null
    const description = values.description?.trim() || null
    const deptId = values.dept_id ?? null

    if (dialog.mode === 'edit' && dialog.user) {
      update.mutate(
        {
          id: dialog.user.id,
          body: {
            nickname: values.nickname!.trim(),
            email,
            phone,
            status: values.status,
            description,
            dept_id: deptId,
          },
        },
        { onSuccess: close },
      )
    } else {
      create.mutate(
        {
          username: values.username!.trim(),
          nickname: values.nickname?.trim() || undefined,
          password: values.password?.trim() || undefined,
          email,
          phone,
          status: values.status,
          description,
          ...(canManageRoles ? { role_ids: values.role_ids ?? [] } : {}),
          dept_id: deptId,
        },
        {
          onSuccess: (result) => {
            close()
            if (result.temporary_password) {
              setIssuedPassword({
                username: result.username,
                password: result.temporary_password,
              })
            }
          },
        },
      )
    }
  }

  const confirmDelete = (user: UserListItem) =>
    modal.confirm({
      title: `删除用户「${user.username}」？`,
      content: '删除后可在回收站恢复。',
      okButtonProps: { danger: true },
      onOk: () => remove.mutateAsync(user.id),
    })

  const confirmRestore = (user: UserListItem) =>
    modal.confirm({
      title: `恢复用户「${user.username}」？`,
      content: '恢复后保留删除前的状态。',
      onOk: () => restore.mutateAsync(user.id),
    })

  const confirmHardDelete = (user: UserListItem) =>
    modal.confirm({
      title: `彻底删除用户「${user.username}」？`,
      content: '此操作不可恢复。',
      okButtonProps: { danger: true },
      onOk: () => hardDelete.mutateAsync(user.id),
    })

  const confirmBatchDelete = () => {
    if (!activeSelectedIds.length) return
    modal.confirm({
      title: `批量删除 ${activeSelectedIds.length} 个用户？`,
      content: '用户将进入回收站，可恢复。',
      okText: '删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await batchRemove.mutateAsync(activeSelectedIds)
        setSelectedIds([])
      },
    })
  }

  const confirmBatchRestore = () => {
    if (!activeSelectedIds.length) return
    modal.confirm({
      title: `批量恢复 ${activeSelectedIds.length} 个用户？`,
      content: '恢复后保留删除前的状态。',
      onOk: async () => {
        await batchRestore.mutateAsync(activeSelectedIds)
        setSelectedIds([])
      },
    })
  }

  const confirmBatchHardDelete = () => {
    if (!activeSelectedIds.length) return
    modal.confirm({
      title: `批量彻底删除 ${activeSelectedIds.length} 个用户？`,
      content: '此操作不可恢复。',
      okText: '彻底删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await batchHardDelete.mutateAsync(activeSelectedIds)
        setSelectedIds([])
      },
    })
  }

  const canResetPassword = can('iam:user:admin_update')

  const submitResetPassword = async (password?: string) => {
    if (!resetTarget) return null
    return resetPassword.mutateAsync({ id: resetTarget.id, password })
  }

  const pending = create.isPending || update.isPending

  return (
    <div>
      <UserToolbar
        keyword={keyword}
        status={status}
        userType={userType}
        deptId={deptId}
        needChangePassword={needChangePassword}
        recycleMode={recycleMode}
        onChange={updateQuery}
        onRecycleModeChange={(next) => updateQuery({ deleted: next ? 'true' : undefined })}
        onCreate={openCreate}
      />
      <Platform
        desktop={
          <TablePanel>
            <BatchActionBar
              pageIds={users.map((user) => user.id)}
              selectedIds={activeSelectedIds}
              onChange={setSelectedIds}
              onRefresh={refetch}
              refreshing={isFetching}
            >
              {recycleMode ? (
                <>
                  {canRestore && (
                    <Button
                      disabled={!activeSelectedIds.length}
                      onClick={confirmBatchRestore}
                    >
                      批量恢复
                    </Button>
                  )}
                  {canHardDelete && (
                    <Button
                      danger
                      disabled={!activeSelectedIds.length}
                      onClick={confirmBatchHardDelete}
                    >
                      批量彻底删除
                    </Button>
                  )}
                </>
              ) : (
                canDelete && (
                  <Button
                    danger
                    disabled={!activeSelectedIds.length}
                    onClick={confirmBatchDelete}
                  >
                    批量删除
                  </Button>
                )
              )}
            </BatchActionBar>
            <UserTable
              users={users}
              loading={isLoading}
              error={error}
              total={data?.total ?? 0}
              page={page}
              pageSize={pageSize}
              selectedRowKeys={activeSelectedIds}
              onSelectionChange={setSelectedIds}
              recycleMode={recycleMode}
              selfId={me?.user_id}
              canResetPassword={!recycleMode && canResetPassword}
              canManageRoles={!recycleMode && canManageRoles}
              onResetPassword={setResetTarget}
              onManageRoles={setRoleTarget}
              onView={(user) => setViewingId(user.id)}
              onEdit={openEdit}
              onDelete={confirmDelete}
              onRestore={confirmRestore}
              onHardDelete={confirmHardDelete}
              statusPendingId={setStatus.isPending ? setStatus.variables?.id : undefined}
              onStatusChange={(user, status) => setStatus.mutate({ id: user.id, status })}
              onPageChange={(nextPage, nextSize) =>
                updateQuery({ page: String(nextPage), page_size: String(nextSize) })
              }
              sortBy={sortBy}
              order={order}
              onSortChange={(nextSortBy, nextOrder) =>
                updateQuery({
                  sort_by: nextSortBy ? nextSortBy : undefined,
                  order: nextOrder ? nextOrder : undefined,
                })
              }
            />
          </TablePanel>
        }
        mobile={
          <UserCardList
            users={users}
            loading={isLoading}
            error={error}
            recycleMode={recycleMode}
            canResetPassword={!recycleMode && canResetPassword}
            canManageRoles={!recycleMode && canManageRoles}
            selfId={me?.user_id}
            onResetPassword={setResetTarget}
            onManageRoles={setRoleTarget}
            onView={(user) => setViewingId(user.id)}
            onEdit={openEdit}
            onDelete={confirmDelete}
            onRestore={confirmRestore}
            onHardDelete={confirmHardDelete}
          />
        }
      />
      <UserDetailDrawer
        open={!!viewingId}
        userId={viewingId}
        onClose={() => setViewingId(undefined)}
      />
      <UserFormDrawer
        open={dialog.open}
        mode={dialog.mode}
        user={dialog.user}
        canAssignRoles={canManageRoles}
        pending={pending}
        onSubmit={submit}
        onClose={close}
      />
      {resetTarget && (
        <ResetPasswordModal
          user={resetTarget}
          onSubmit={submitResetPassword}
          onClose={() => setResetTarget(null)}
        />
      )}
      {roleTarget && (
        <UserRolesDrawer user={roleTarget} onClose={() => setRoleTarget(null)} />
      )}
      <TemporaryPasswordModal
        username={issuedPassword?.username ?? null}
        password={issuedPassword?.password ?? null}
        onClose={() => setIssuedPassword(null)}
      />
    </div>
  )
}
