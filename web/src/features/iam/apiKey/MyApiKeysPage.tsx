import { Alert, App, Button, Card, Empty, Space, Tooltip } from 'antd'
import { useState } from 'react'

import { useMe } from '@features/auth'
import { Platform } from '@shared/platform'

import { BatchActionBar } from '../components/BatchActionBar'
import { RecycleModeSwitch } from '../components/RecycleModeSwitch'
import { ApiKeyFormDrawer } from './components/ApiKeyFormDrawer'
import { ApiKeyTokenModal } from './components/ApiKeyTokenModal'
import { ApiKeyTable } from './components/desktop/ApiKeyTable'
import { ApiKeyCardList } from './components/mobile/ApiKeyCardList'
import { useApiKeyMutations } from './hooks/useApiKeyMutations'
import { useMyApiKeys, useRecyclePolicy } from './hooks/useApiKeys'
import type { ApiKey, ApiKeyFormValues } from './types'
import { toCreateApiKeyReq, toUpdateApiKeyReq } from './utils'

interface DialogState {
  mode: 'create' | 'edit'
  key?: ApiKey
}

const MAX_BATCH_SIZE = 100

/**
 * 个人中心 · API 密钥。
 * 正常视图：创建 / 编辑 / 启停 / 吊销 / 软删；回收站：恢复（软删记录）。
 * 失效（过期 / 吊销）只读，只能删除。
 */
export default function MyApiKeysPage() {
  const { data: me } = useMe()
  const [recycleMode, setRecycleMode] = useState(false)
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const { data = [], isLoading, error, refetch, isFetching } = useMyApiKeys(recycleMode)
  const { data: policy } = useRecyclePolicy(recycleMode)
  const {
    create, update, setStatus,
    revoke, batchRevoke,
    remove, batchRemove,
    restore, batchRestore,
  } = useApiKeyMutations()
  const { modal } = App.useApp()

  const [dialog, setDialog] = useState<DialogState | null>(null)
  const [issued, setIssued] = useState<{ name: string; token: string } | null>(null)

  const activeSelectedIds = selectedIds.filter((id) => data.some((key) => key.id === id))
  const pageIds = data.map((key) => key.id)

  const canCreate = me != null && me.user_type !== 'super_admin'
  const pending = create.isPending || update.isPending
  const statusPendingId = setStatus.isPending ? setStatus.variables?.id : undefined

  const switchRecycle = (next: boolean) => {
    setRecycleMode(next)
    setSelectedIds([])
  }

  const openCreate = () => setDialog({ mode: 'create' })
  const openEdit = (key: ApiKey) => setDialog({ mode: 'edit', key })
  const closeDialog = () => setDialog(null)

  const submit = async (values: ApiKeyFormValues) => {
    try {
      if (dialog?.mode === 'edit' && dialog.key) {
        await update.mutateAsync({ id: dialog.key.id, body: toUpdateApiKeyReq(values) })
      } else {
        const created = await create.mutateAsync(toCreateApiKeyReq(values))
        setIssued({ name: created.name, token: created.token })
      }
      closeDialog()
    } catch {
      // 错误提示由 mutation 统一处理，抽屉保留以便重试
    }
  }

  const ensureBatchSize = (ids: string[]) => {
    if (ids.length <= MAX_BATCH_SIZE) return true
    modal.warning({
      title: '超出单次上限',
      content: `单次最多 ${MAX_BATCH_SIZE} 个，请分批操作。`,
    })
    return false
  }

  const confirmRevoke = (key: ApiKey) =>
    modal.confirm({
      title: `吊销 API Key「${key.name}」？`,
      content: (
        <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
          <li>凭据立即失效，使用该 key 的调用会中断。</li>
          <li>记录保留，但吊销是终态，不可恢复为可用。</li>
        </ul>
      ),
      okText: '吊销',
      okButtonProps: { danger: true },
      onOk: () => revoke.mutateAsync({ id: key.id }),
    })

  const confirmDelete = (key: ApiKey) =>
    modal.confirm({
      title: `删除 API Key「${key.name}」？`,
      content: (
        <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
          <li>进入回收站（只显示保留期内的记录），期间该 key 不可用。</li>
          <li>可在回收站恢复；若原本有效，恢复后凭据重新可用。</li>
        </ul>
      ),
      okText: '删除',
      okButtonProps: { danger: true },
      onOk: () => remove.mutateAsync({ id: key.id }),
    })

  const confirmRestore = (key: ApiKey) =>
    modal.confirm({
      title: `恢复 API Key「${key.name}」？`,
      content: '若该 key 未被吊销且未过期，恢复后凭据重新可用。',
      onOk: () => restore.mutateAsync({ id: key.id }),
    })

  const confirmBatchRevoke = () => {
    if (!activeSelectedIds.length || !ensureBatchSize(activeSelectedIds)) return
    modal.confirm({
      title: `批量吊销 ${activeSelectedIds.length} 个 API Key？`,
      content: '选中项必须全部未失效；凭据立即失效、记录保留，吊销不可恢复。',
      okText: '吊销',
      okButtonProps: { danger: true },
      onOk: async () => {
        await batchRevoke.mutateAsync({ ids: activeSelectedIds })
        setSelectedIds([])
      },
    })
  }

  const confirmBatchDelete = () => {
    if (!activeSelectedIds.length || !ensureBatchSize(activeSelectedIds)) return
    modal.confirm({
      title: `批量删除 ${activeSelectedIds.length} 个 API Key？`,
      content: '进入回收站，期间不可用；可在回收站恢复。',
      okText: '删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await batchRemove.mutateAsync({ ids: activeSelectedIds })
        setSelectedIds([])
      },
    })
  }

  const confirmBatchRestore = () => {
    if (!activeSelectedIds.length || !ensureBatchSize(activeSelectedIds)) return
    modal.confirm({
      title: `批量恢复 ${activeSelectedIds.length} 个 API Key？`,
      content: '原本有效的 key 恢复后凭据重新可用。',
      onOk: async () => {
        await batchRestore.mutateAsync({ ids: activeSelectedIds })
        setSelectedIds([])
      },
    })
  }

  const tableProps = {
    keys: data,
    loading: isLoading,
    error,
    recycleMode,
    canUpdate: !recycleMode,
    canRevoke: !recycleMode,
    canDelete: !recycleMode,
    canRestore: recycleMode,
    canHardDelete: false,
    selectedRowKeys: activeSelectedIds,
    onSelectionChange: setSelectedIds,
    statusPendingId,
    onEdit: recycleMode ? undefined : openEdit,
    onToggle: (key: ApiKey, status: ApiKey['status']) =>
      setStatus.mutate({ id: key.id, status }),
    onRevoke: confirmRevoke,
    onDelete: confirmDelete,
    onRestore: recycleMode ? confirmRestore : undefined,
  }

  const title = (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
      <span style={{ minWidth: 0 }}>API 密钥</span>
      {/* 切换器固定在左侧，避免右侧「新建」按钮出现/消失时位移 */}
      <RecycleModeSwitch value={recycleMode} onChange={switchRecycle} />
      <span style={{ flex: 1 }} />
      {!recycleMode && (
        <Tooltip title={canCreate ? undefined : '超级管理员不允许创建 API Key'}>
          <span>
            <Button type="primary" disabled={!canCreate} onClick={openCreate}>
              新建 API Key
            </Button>
          </span>
        </Tooltip>
      )}
    </div>
  )

  return (
    <Card title={title} loading={isLoading}>
      {recycleMode && policy && (
        <Space style={{ marginBottom: 12 }}>
          <span style={{ color: '#999' }}>
            回收站只显示最近 {policy.retention_days} 天删除的记录；恢复后若原本有效，凭据重新可用。
          </span>
        </Space>
      )}
      {error ? (
        <Alert type="error" message={error.message} showIcon />
      ) : data.length === 0 ? (
        <Empty description={recycleMode ? '回收站为空' : '暂无 API Key'} />
      ) : (
        <Platform
          desktop={
            <div>
              <BatchActionBar
                pageIds={pageIds}
                selectedIds={activeSelectedIds}
                onChange={setSelectedIds}
                onRefresh={refetch}
                refreshing={isFetching}
              >
                {recycleMode ? (
                  <Button disabled={!activeSelectedIds.length} onClick={confirmBatchRestore}>
                    批量恢复
                  </Button>
                ) : (
                  <>
                    <Button
                      danger
                      disabled={!activeSelectedIds.length}
                      onClick={confirmBatchRevoke}
                    >
                      批量吊销
                    </Button>
                    <Button
                      danger
                      disabled={!activeSelectedIds.length}
                      onClick={confirmBatchDelete}
                    >
                      批量删除
                    </Button>
                  </>
                )}
              </BatchActionBar>
              <ApiKeyTable {...tableProps} />
            </div>
          }
          mobile={<ApiKeyCardList {...tableProps} />}
        />
      )}

      <ApiKeyFormDrawer
        open={dialog !== null}
        mode={dialog?.mode ?? 'create'}
        initial={dialog?.key}
        pending={pending}
        onSubmit={submit}
        onClose={closeDialog}
      />
      <ApiKeyTokenModal
        name={issued?.name ?? null}
        token={issued?.token ?? null}
        onClose={() => setIssued(null)}
      />
    </Card>
  )
}
