import { App, Button } from 'antd'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { usePermission } from '@features/auth'
import { Platform } from '@shared/platform'

import type { SortOrder } from '../types'
import { RoleDetailDrawer } from './components/RoleDetailDrawer'
import { RoleFormDrawer } from './components/RoleFormDrawer'
import { RoleMembersDrawer } from './components/RoleMembersDrawer'
import { RoleToolbar } from './components/RoleToolbar'
import { BatchActionBar } from '../components/BatchActionBar'
import { TablePanel } from '../components/TablePanel'
import { RoleTable } from './components/desktop/RoleTable'
import { RoleCardList } from './components/mobile/RoleCardList'
import { useRoleMutations } from './hooks/useRoleMutations'
import { useRoles } from './hooks/useRoles'
import type { GetRolesQuery, Role, RoleFormValues, RoleListItem, RoleSortField } from './types'

interface DialogState {
  open: boolean
  mode: 'create' | 'edit' | 'view'
  role?: Role
}

/**
 * 角色管理页：列表 + 新建/编辑/查看（基础信息 + 数据范围部门 + 权限树）。
 * 列表已含权限/部门集（后端同 schema），故「查看/编辑」直接用行数据、无需再拉详情。
 * 写接口「全合」：POST / PUT 都提交整份角色（PUT 语义：传什么就设成什么）。
 */
export default function RolePage() {
  const [params, setParams] = useSearchParams()
  const {
    create, update, remove, setStatus, restore, hardDelete,
    batchRemove, batchRestore, batchHardDelete,
  } = useRoleMutations()
  const { modal } = App.useApp()
  const { can } = usePermission()
  const canDelete = can('iam:role:admin_delete')
  const canRestore = can('iam:role:admin_restore')
  const canHardDelete = can('iam:role:admin_hard_delete')
  const canReadMembers = can('iam:user_role:admin_read') && can('iam:user:admin_read')
  const canManageMembers = can('iam:user_role:admin_assign') && can('iam:user:admin_read')
  const canViewMembers = canReadMembers
  const [dialog, setDialog] = useState<DialogState>({ open: false, mode: 'create' })
  const [membersTarget, setMembersTarget] = useState<RoleListItem | null>(null)
  const [selectedIds, setSelectedIds] = useState<string[]>([])

  const page = Number(params.get('page') ?? '1') || 1
  const pageSize = Number(params.get('page_size') ?? '10') || 10
  const keyword = params.get('keyword') ?? ''
  const recycleMode = params.get('deleted') === 'true'
  const sortBy = (params.get('sort_by') as RoleSortField | null) ?? 'created_at'
  const order = (params.get('order') as SortOrder | null) ?? 'desc'

  const query: GetRolesQuery = {
    page,
    page_size: pageSize,
    keyword: keyword || undefined,
    deleted: recycleMode || undefined,
    sort_by: sortBy,
    order,
  }
  const { data, isLoading, error, refetch, isFetching } = useRoles(query)
  const roles = data?.data ?? []
  // 数据刷新后剔除已不在当前页的选择（如单行删除后），避免批量操作带上过期 id。
  const activeSelectedIds = selectedIds.filter((id) => roles.some((role) => role.id === id))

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
  const openView = (role: Role) => setDialog({ open: true, mode: 'view', role })
  const openEdit = (role: Role) => setDialog({ open: true, mode: 'edit', role })
  const close = () => setDialog((prev) => ({ ...prev, open: false }))

  const submit = (values: RoleFormValues, permissionIds: string[]) => {
    const dataScope = values.data_scope
    // 部门集仅在 custom 语义下有效；其余范围传空（整体替换 = 传什么就是什么）
    const deptIds = dataScope === 'custom' ? (values.dept_ids ?? []) : []
    const description = values.description?.trim() || null

    if (dialog.mode === 'edit' && dialog.role) {
      update.mutate(
        {
          id: dialog.role.id,
          body: {
            name: values.name.trim(),
            data_scope: dataScope,
            description,
            status: values.status ?? dialog.role.status,
            permission_ids: permissionIds,
            dept_ids: deptIds,
          },
        },
        { onSuccess: close },
      )
    } else {
      create.mutate(
        {
          code: values.code.trim(),
          name: values.name.trim(),
          data_scope: dataScope,
          description,
          status: values.status ?? 'active',
          permission_ids: permissionIds,
          dept_ids: deptIds,
        },
        { onSuccess: close },
      )
    }
  }

  const confirmDelete = (role: Role) =>
    modal.confirm({
      title: `删除角色「${role.name}」？`,
      okButtonProps: { danger: true },
      onOk: () => remove.mutateAsync(role.id),
    })

  const confirmRestore = (role: Role) =>
    modal.confirm({
      title: `恢复角色「${role.name}」？`,
      content: '恢复后保留删除前的状态。',
      onOk: () => restore.mutateAsync(role.id),
    })

  const confirmHardDelete = (role: Role) =>
    modal.confirm({
      title: `彻底删除角色「${role.name}」？`,
      content: '此操作不可恢复。',
      okButtonProps: { danger: true },
      onOk: () => hardDelete.mutateAsync(role.id),
    })

  const confirmBatchDelete = () => {
    if (!activeSelectedIds.length) return
    modal.confirm({
      title: `批量删除 ${activeSelectedIds.length} 个角色？`,
      content: '角色将进入回收站，可恢复。',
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
      title: `批量恢复 ${activeSelectedIds.length} 个角色？`,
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
      title: `批量彻底删除 ${activeSelectedIds.length} 个角色？`,
      content: '此操作不可恢复。',
      okText: '彻底删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await batchHardDelete.mutateAsync(activeSelectedIds)
        setSelectedIds([])
      },
    })
  }

  const pending = create.isPending || update.isPending

  return (
    <div>
      <RoleToolbar
        keyword={keyword}
        recycleMode={recycleMode}
        onKeywordChange={(value) => updateQuery({ keyword: value.trim() || undefined })}
        onRecycleModeChange={(next) => updateQuery({ deleted: next ? 'true' : undefined })}
        onCreate={openCreate}
      />
      <Platform
        desktop={
          <TablePanel>
            <BatchActionBar
              pageIds={roles.map((role) => role.id)}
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
            <RoleTable
              roles={roles}
              loading={isLoading}
              error={error}
              total={data?.total ?? 0}
              page={page}
              pageSize={pageSize}
              selectedRowKeys={activeSelectedIds}
              onSelectionChange={setSelectedIds}
              recycleMode={recycleMode}
              canViewMembers={!recycleMode && canViewMembers}
              onViewMembers={setMembersTarget}
              onView={openView}
              onEdit={openEdit}
              onDelete={confirmDelete}
              onRestore={confirmRestore}
              onHardDelete={confirmHardDelete}
              statusPendingId={setStatus.isPending ? setStatus.variables?.id : undefined}
              onStatusChange={(role, status) => setStatus.mutate({ id: role.id, status })}
              sortBy={sortBy}
              order={order}
              onSortChange={(nextSortBy, nextOrder) =>
                updateQuery({
                  sort_by: nextSortBy ?? undefined,
                  order: nextOrder ?? undefined,
                })
              }
              onPageChange={(nextPage, nextSize) =>
                updateQuery({ page: String(nextPage), page_size: String(nextSize) })
              }
            />
          </TablePanel>
        }
        mobile={
          <RoleCardList
            roles={roles}
            loading={isLoading}
            error={error}
            recycleMode={recycleMode}
            canViewMembers={!recycleMode && canViewMembers}
            onViewMembers={setMembersTarget}
            onView={openView}
            onEdit={openEdit}
            onDelete={confirmDelete}
            onRestore={confirmRestore}
            onHardDelete={confirmHardDelete}
          />
        }
      />
      {dialog.mode === 'view' ? (
        <RoleDetailDrawer open={dialog.open} roleId={dialog.role?.id} onClose={close} />
      ) : (
        <RoleFormDrawer
          open={dialog.open}
          mode={dialog.mode}
          initial={dialog.role}
          pending={pending}
          onSubmit={submit}
          onClose={close}
        />
      )}
      {membersTarget && (
        <RoleMembersDrawer
          role={membersTarget}
          canManage={canManageMembers}
          onClose={() => setMembersTarget(null)}
        />
      )}
    </div>
  )
}
