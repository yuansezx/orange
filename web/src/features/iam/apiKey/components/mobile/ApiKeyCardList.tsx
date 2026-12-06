import { ActionSheet, ErrorBlock, List, Tag } from 'antd-mobile'
import { useState } from 'react'

import type { Status } from '../../../types'
import {
  API_KEY_DATA_SCOPE_LABELS,
  API_KEY_STATE_COLORS,
  API_KEY_STATE_LABELS,
  isInvalidState,
} from '../../constants'
import type { ApiKey, ApiKeyRow } from '../../types'
import { formatDate, formatTime } from '../../utils'

interface Props {
  keys: ApiKeyRow[]
  loading: boolean
  error: Error | null
  admin?: boolean
  recycleMode?: boolean
  canUpdate: boolean
  canRevoke: boolean
  canDelete: boolean
  canRestore?: boolean
  canHardDelete?: boolean
  onEdit?: (key: ApiKeyRow) => void
  onToggle: (key: ApiKeyRow, status: Status) => void
  onRevoke: (key: ApiKeyRow) => void
  onDelete: (key: ApiKeyRow) => void
  onRestore?: (key: ApiKeyRow) => void
  onHardDelete?: (key: ApiKeyRow) => void
}

function dataScopeText(key: ApiKey) {
  if (key.data_scope_kind === 'custom') {
    return `${API_KEY_DATA_SCOPE_LABELS.custom}（${key.data_scope_dept_ids.length}）`
  }
  return API_KEY_DATA_SCOPE_LABELS[key.data_scope_kind]
}

/** 【分叉档 · 移动】API Key 卡片列表；点项弹 ActionSheet 出操作。 */
export function ApiKeyCardList({
  keys,
  loading,
  error,
  admin = false,
  recycleMode = false,
  canUpdate,
  canRevoke,
  canDelete,
  canRestore = false,
  canHardDelete = false,
  onEdit,
  onToggle,
  onRevoke,
  onDelete,
  onRestore,
  onHardDelete,
}: Props) {
  const [active, setActive] = useState<ApiKeyRow | null>(null)

  if (error) {
    return <ErrorBlock status="default" title="加载失败" description={error.message} />
  }

  const activeInvalid = active ? isInvalidState(active.state) : false
  const actions = recycleMode
    ? [
        ...(canRestore && onRestore
          ? [{ key: 'restore', text: '恢复', description: '恢复后若原本有效，凭据重新可用' }]
          : []),
        ...(canHardDelete && onHardDelete
          ? [{
              key: 'hardDelete',
              text: '彻底删除',
              danger: true,
              description: '物理删除，不可恢复',
            }]
          : []),
      ]
    : [
        ...(onEdit && !activeInvalid ? [{ key: 'edit', text: '编辑' }] : []),
        {
          key: 'toggle',
          text: active?.status === 'active' ? '停用' : '启用',
          disabled: activeInvalid || !canUpdate,
          description: activeInvalid ? '已失效，不可启停' : undefined,
        },
        {
          key: 'revoke',
          text: '吊销',
          danger: true,
          disabled: activeInvalid || !canRevoke,
          description: activeInvalid ? '已失效，不可吊销' : '凭据立即失效，记录保留',
        },
        {
          key: 'delete',
          text: '删除',
          danger: true,
          disabled: !canDelete,
          description: canDelete ? '进入回收站，可恢复' : '无删除权限',
        },
        ...(canHardDelete && onHardDelete
          ? [{
              key: 'hardDelete',
              text: '彻底删除',
              danger: true,
              description: '任意状态直接物理删除，不可恢复',
            }]
          : []),
      ]

  return (
    <>
      <List>
        {keys.map((key) => (
          <List.Item
            key={key.id}
            onClick={() => setActive(key)}
            description={
              <div>
                <div style={{ fontFamily: 'monospace' }}>{key.token_masked}</div>
                <div>
                  {admin && key.username ? `${key.username} · ` : ''}
                  {dataScopeText(key)}
                </div>
                <div>
                  过期 {key.expires_at ? formatTime(key.expires_at) : '永久'}
                  {' · '}最近使用 {formatDate(key.last_used_at)}
                </div>
                {recycleMode && key.deleted_at && (
                  <div>删除于 {formatTime(key.deleted_at)}</div>
                )}
              </div>
            }
            extra={
              <Tag color={API_KEY_STATE_COLORS[key.state]}>
                {API_KEY_STATE_LABELS[key.state]}
              </Tag>
            }
          >
            {key.name}
          </List.Item>
        ))}
        {loading && <List.Item>加载中…</List.Item>}
        {!loading && keys.length === 0 && <List.Item>暂无 API Key</List.Item>}
      </List>

      <ActionSheet
        visible={active !== null}
        cancelText="取消"
        onClose={() => setActive(null)}
        actions={actions}
        onAction={(action) => {
          if (!active) return
          const target = active
          setActive(null)
          if (action.key === 'edit') onEdit?.(target)
          else if (action.key === 'toggle') {
            onToggle(target, target.status === 'active' ? 'disabled' : 'active')
          } else if (action.key === 'revoke') onRevoke(target)
          else if (action.key === 'delete') onDelete(target)
          else if (action.key === 'restore') onRestore?.(target)
          else if (action.key === 'hardDelete') onHardDelete?.(target)
        }}
      />
    </>
  )
}
