import { App, Button, Select, Space } from 'antd'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { usePermission } from '@features/auth'
import { Platform } from '@shared/platform'

import { BatchActionBar } from '../components/BatchActionBar'
import { RecycleModeSwitch } from '../components/RecycleModeSwitch'
import { TablePanel } from '../components/TablePanel'
import { UserSelect } from '../components/UserSelect'
import { API_KEY_STATE_OPTIONS } from './constants'
import { ApiKeyTable } from './components/desktop/ApiKeyTable'
import { ApiKeyCardList } from './components/mobile/ApiKeyCardList'
import { useApiKeyMutations } from './hooks/useApiKeyMutations'
import { useAdminApiKeys } from './hooks/useApiKeys'
import type { ApiKeyRow, ApiKeyState } from './types'

const MAX_BATCH_SIZE = 100

/**
 * 后台 · API 密钥管理。
 * 正常视图：启停 / 吊销 / 软删；回收站：恢复 / 彻底删除。
 * 失效（过期 / 吊销）只读，只能删除。
 */
export default function AdminApiKeysPage() {
  const [params, setParams] = useSearchParams()
  const { modal } = App.useApp()
  const { can } = usePermission()
  const {
    setStatus, revoke, batchRevoke, remove, batchRemove,
    restore, batchRestore, hardDelete, batchHardDelete,
  } = useApiKeyMutations()

  const userId = params.get('user_id') ?? undefined
  const state = (params.get('state') as ApiKeyState | null) ?? undefined
  const recycleMode = params.get('deleted') === 'true'

  const { data = [], isLoading, error, refetch, isFetching } = useAdminApiKeys({
    user_id: userId,
    state,
    deleted: recycleMode || undefined,
  })

  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const activeSelectedIds = selectedIds.filter((id) => data.some((key) => key.id === id))
  const pageIds = data.map((key) => key.id)

  const canReadUsers = can('iam:user:admin_read')
  const canUpdate = !recycleMode && can('iam:api_key:admin_update')
  const canRevoke = !recycleMode && can('iam:api_key:admin_revoke')
  const canDelete = !recycleMode && can('iam:api_key:admin_delete')
  const canRestore = recycleMode && can('iam:api_key:admin_restore')
  // 任意状态可直接硬删，正常视图与回收站都提供
  const canHardDelete = can('iam:api_key:admin_hard_delete')
  const statusPendingId = setStatus.isPending ? setStatus.variables?.id : undefined

  const updateQuery = (patch: Record<string, string | undefined>) => {
    setSelectedIds([])
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(patch)) {
      if (value) next.set(key, value)
      else next.delete(key)
    }
    setParams(next, { replace: true })
  }

  const ensureBatchSize = (ids: string[]) => {
    if (ids.length <= MAX_BATCH_SIZE) return true
    modal.warning({
      title: '超出单次上限',
      content: `单次最多 ${MAX_BATCH_SIZE} 个，请分批操作。`,
    })
    return false
  }

  const confirmRevoke = (key: ApiKeyRow) =>
    modal.confirm({
      title: `吊销 API Key「${key.name}」？`,
      content: (
        <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
          <li>凭据立即失效，该用户的外部调用会中断。</li>
          <li>记录保留，但吊销是终态，不可恢复为可用。</li>
        </ul>
      ),
      okText: '吊销',
      okButtonProps: { danger: true },
      onOk: () => revoke.mutateAsync({ id: key.id, admin: true }),
    })

  const confirmDelete = (key: ApiKeyRow) =>
    modal.confirm({
      title: `删除 API Key「${key.name}」？`,
      content: (
        <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
          <li>进入管理侧回收站，期间该 key 不可用。</li>
          <li>可在回收站恢复；若原本有效，恢复后凭据重新可用。</li>
        </ul>
      ),
      okText: '删除',
      okButtonProps: { danger: true },
      onOk: () => remove.mutateAsync({ id: key.id, admin: true }),
    })

  const confirmRestore = (key: ApiKeyRow) =>
    modal.confirm({
      title: `恢复 API Key「${key.name}」？`,
      content: (
        <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
          <li>只恢复软删记录；不影响吊销 / 过期状态。</li>
          <li>若该 key 原本有效，恢复后凭据重新可用。</li>
        </ul>
      ),
      onOk: () => restore.mutateAsync({ id: key.id, admin: true }),
    })

  const confirmHardDelete = (key: ApiKeyRow) =>
    modal.confirm({
      title: `彻底删除 API Key「${key.name}」？`,
      content: (
        <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
          <li>任意状态可直接物理删除，无需先软删。</li>
          <li>不可恢复；审计快照保留删除前信息（不含 token_hash）。</li>
        </ul>
      ),
      okText: '彻底删除',
      okButtonProps: { danger: true },
      onOk: () => hardDelete.mutateAsync(key.id),
    })

  const confirmBatchRevoke = () => {
    if (!activeSelectedIds.length || !ensureBatchSize(activeSelectedIds)) return
    modal.confirm({
      title: `批量吊销 ${activeSelectedIds.length} 个 API Key？`,
      content: '选中项必须全部未失效；凭据立即失效、记录保留，吊销不可恢复。',
      okText: '吊销',
      okButtonProps: { danger: true },
      onOk: async () => {
        await batchRevoke.mutateAsync({ ids: activeSelectedIds, admin: true })
        setSelectedIds([])
      },
    })
  }

  const confirmBatchDelete = () => {
    if (!activeSelectedIds.length || !ensureBatchSize(activeSelectedIds)) return
    modal.confirm({
      title: `批量删除 ${activeSelectedIds.length} 个 API Key？`,
      content: '进入管理侧回收站，期间不可用；可在回收站恢复。',
      okText: '删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await batchRemove.mutateAsync({ ids: activeSelectedIds, admin: true })
        setSelectedIds([])
      },
    })
  }

  const confirmBatchRestore = () => {
    if (!activeSelectedIds.length || !ensureBatchSize(activeSelectedIds)) return
    modal.confirm({
      title: `批量恢复 ${activeSelectedIds.length} 个 API Key？`,
      content: '只恢复软删记录；原本有效的 key 恢复后凭据重新可用。',
      onOk: async () => {
        await batchRestore.mutateAsync({ ids: activeSelectedIds, admin: true })
        setSelectedIds([])
      },
    })
  }

  const confirmBatchHardDelete = () => {
    if (!activeSelectedIds.length || !ensureBatchSize(activeSelectedIds)) return
    modal.confirm({
      title: `批量彻底删除 ${activeSelectedIds.length} 个 API Key？`,
      content: '任意状态直接物理删除，不可恢复；审计快照保留（不含 token_hash）。',
      okText: '彻底删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await batchHardDelete.mutateAsync(activeSelectedIds)
        setSelectedIds([])
      },
    })
  }

  const tableProps = {
    keys: data,
    loading: isLoading,
    error,
    admin: true,
    recycleMode,
    canUpdate,
    canRevoke,
    canDelete,
    canRestore,
    canHardDelete,
    selectedRowKeys: activeSelectedIds,
    onSelectionChange: setSelectedIds,
    statusPendingId,
    onToggle: (key: ApiKeyRow, next: ApiKeyRow['status']) =>
      setStatus.mutate({ id: key.id, status: next, admin: true }),
    onRevoke: confirmRevoke,
    onDelete: confirmDelete,
    onRestore: confirmRestore,
    onHardDelete: confirmHardDelete,
  }

  return (
    <div>
      <Space style={{ display: 'flex', marginBottom: 16, flexWrap: 'wrap' }} size={12}>
        <RecycleModeSwitch
          value={recycleMode}
          onChange={(next) => updateQuery({ deleted: next ? 'true' : undefined })}
        />
        {canReadUsers && (
          <div style={{ width: 240 }}>
            <UserSelect
              value={userId}
              onChange={(value) => updateQuery({ user_id: value })}
              placeholder="筛选所属用户"
            />
          </div>
        )}
        <Select
          allowClear
          placeholder="状态"
          style={{ width: 130 }}
          value={state}
          options={API_KEY_STATE_OPTIONS}
          onChange={(value) => updateQuery({ state: value })}
        />
      </Space>

      <Platform
        desktop={
          <TablePanel>
            <BatchActionBar
              pageIds={pageIds}
              selectedIds={activeSelectedIds}
              onChange={setSelectedIds}
              onRefresh={refetch}
              refreshing={isFetching}
            >
              {recycleMode ? (
                <>
                  {canRestore && (
                    <Button disabled={!activeSelectedIds.length} onClick={confirmBatchRestore}>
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
                <>
                  {canRevoke && (
                    <Button
                      danger
                      disabled={!activeSelectedIds.length}
                      onClick={confirmBatchRevoke}
                    >
                      批量吊销
                    </Button>
                  )}
                  {canDelete && (
                    <Button
                      danger
                      disabled={!activeSelectedIds.length}
                      onClick={confirmBatchDelete}
                    >
                      批量删除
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
              )}
            </BatchActionBar>
            <ApiKeyTable {...tableProps} />
          </TablePanel>
        }
        mobile={<ApiKeyCardList {...tableProps} />}
      />
    </div>
  )
}
