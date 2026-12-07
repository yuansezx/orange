import { App, Button } from 'antd'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { usePermission } from '@features/auth'
import { BatchActionBar, TablePanel } from '@shared/ui'

import { AdminGroupDetailDrawer } from './AdminGroupDetailDrawer'
import { AdminGroupTable } from './AdminGroupTable'
import { AdminGroupToolbar } from './AdminGroupToolbar'
import { GROUP_STATUS_LABEL } from '../constants'
import { useAdminGroupMutations, useAdminGroups } from '../hooks'
import type { Group, GetAdminGroupsQuery, GroupSortField, GroupStatus, SortOrder } from '../types'

const DEFAULT_PAGE_SIZE = 20

/** 管理侧协作组：读全部组（含回收站），恢复 / 彻底删除。 */
export default function AdminGroupsPage() {
  const [params, setParams] = useSearchParams()
  const { modal } = App.useApp()
  const { can } = usePermission()
  const { restore, hardDelete } = useAdminGroupMutations()
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [viewingId, setViewingId] = useState<string>()

  const page = Number(params.get('page') ?? '1') || 1
  const pageSize = Number(params.get('page_size') ?? String(DEFAULT_PAGE_SIZE))
    || DEFAULT_PAGE_SIZE
  const keyword = params.get('keyword') ?? ''
  const statusParam = params.get('status')
  const status = statusParam && statusParam in GROUP_STATUS_LABEL
    ? (statusParam as GroupStatus)
    : undefined
  const recycleMode = params.get('deleted') === 'true'
  const sortBy = (params.get('sort_by') as GroupSortField | null) ?? 'created_at'
  const order = (params.get('order') as SortOrder | null) ?? 'desc'

  const query: GetAdminGroupsQuery = {
    page,
    page_size: pageSize,
    keyword: keyword || undefined,
    status,
    deleted: recycleMode || undefined,
    sort_by: sortBy,
    order,
  }
  const { data, isLoading, error, refetch, isFetching } = useAdminGroups(query)
  const groups = data?.data ?? []
  const activeSelectedIds = selectedIds.filter(
    (id) => groups.some((group) => group.id === id),
  )

  const canRestore = can('collaboration:group:admin_restore')
  const canHardDelete = can('collaboration:group:admin_hard_delete')

  const updateQuery = (patch: Record<string, string | undefined>) => {
    setSelectedIds([])
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(patch)) {
      if (value) next.set(key, value)
      else next.delete(key)
    }
    if (!('page' in patch)) next.set('page', '1')
    setParams(next, { replace: true })
  }

  const confirmRestore = (group: Group) =>
    modal.confirm({
      title: `恢复协作组「${group.name}」？`,
      content: '恢复组及随解散级联软删的成员 / 关系；请求与转移终态不回滚。',
      onOk: async () => {
        await restore.mutateAsync([group.id])
        setViewingId(undefined)
      },
    })

  const confirmHardDelete = (group: Group) =>
    modal.confirm({
      title: `彻底删除协作组「${group.name}」？`,
      content:
        '会级联删除成员、关系、请求、转移、资源索引与共享；模块自己的资源不删除。此操作不可恢复。',
      okText: '彻底删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await hardDelete.mutateAsync([group.id])
        setViewingId(undefined)
      },
    })

  const confirmBatchRestore = () =>
    modal.confirm({
      title: `恢复选中的 ${activeSelectedIds.length} 个协作组？`,
      content: '恢复组及随解散级联软删的成员 / 关系；请求与转移终态不回滚。',
      onOk: async () => {
        await restore.mutateAsync(activeSelectedIds)
        setSelectedIds([])
        setViewingId(undefined)
      },
    })

  const confirmBatchHardDelete = () =>
    modal.confirm({
      title: `彻底删除选中的 ${activeSelectedIds.length} 个协作组？`,
      content:
        '会级联删除成员、关系、请求、转移、资源索引与共享；模块自己的资源不删除。此操作不可恢复。',
      okText: '彻底删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await hardDelete.mutateAsync(activeSelectedIds)
        setSelectedIds([])
        setViewingId(undefined)
      },
    })

  return (
    <div>
      <AdminGroupToolbar
        keyword={keyword}
        status={status}
        recycleMode={recycleMode}
        refreshing={isFetching}
        onKeywordChange={(value) => updateQuery({ keyword: value || undefined })}
        onStatusChange={(value) => updateQuery({ status: value })}
        onRecycleModeChange={(value) =>
          updateQuery({ deleted: value ? 'true' : undefined })}
        onRefresh={() => void refetch()}
      />

      <TablePanel>
        {recycleMode && (
          <BatchActionBar
            pageIds={groups.map((group) => group.id)}
            selectedIds={activeSelectedIds}
            onChange={setSelectedIds}
            onRefresh={() => void refetch()}
            refreshing={isFetching}
          >
            <Button
              disabled={!activeSelectedIds.length || !canRestore}
              onClick={confirmBatchRestore}
            >
              批量恢复
            </Button>
            <Button
              danger
              disabled={!activeSelectedIds.length || !canHardDelete}
              onClick={confirmBatchHardDelete}
            >
              批量彻底删除
            </Button>
          </BatchActionBar>
        )}
        <AdminGroupTable
          groups={groups}
          loading={isLoading}
          error={error}
          total={data?.total ?? 0}
          page={page}
          pageSize={pageSize}
          recycleMode={recycleMode}
          selectedRowKeys={activeSelectedIds}
          canRestore={canRestore}
          canHardDelete={canHardDelete}
          onSelectionChange={recycleMode ? setSelectedIds : undefined}
          onView={(group) => setViewingId(group.id)}
          onRestore={confirmRestore}
          onHardDelete={confirmHardDelete}
          onPageChange={(nextPage, nextSize) =>
            updateQuery({ page: String(nextPage), page_size: String(nextSize) })}
          sortBy={sortBy}
          order={order}
          onSortChange={(nextSortBy, nextOrder) =>
            updateQuery({
              sort_by: nextSortBy,
              order: nextOrder,
            })}
        />
      </TablePanel>

      <AdminGroupDetailDrawer
        open={Boolean(viewingId)}
        groupId={viewingId}
        canRestore={canRestore}
        canHardDelete={canHardDelete}
        onClose={() => setViewingId(undefined)}
        onRestore={confirmRestore}
        onHardDelete={confirmHardDelete}
      />
    </div>
  )
}
