import { Alert, Button, Space, Table, Tag, Tooltip } from 'antd'
import type { TableProps } from 'antd'
import dayjs from 'dayjs'

import { IconEdit, IconRestore, IconShieldLock, IconTrash, IconTrashX } from '@shared/ui'

import { StatusSwitch } from '../../../components/StatusSwitch'
import type { Status } from '../../../types'
import {
  API_KEY_DATA_SCOPE_LABELS,
  API_KEY_STATE_COLORS,
  API_KEY_STATE_LABELS,
  isInvalidState,
} from '../../constants'
import type { ApiKeyRow } from '../../types'
import { formatDate } from '../../utils'

interface Props {
  keys: ApiKeyRow[]
  loading: boolean
  error: Error | null
  /** 管理端：多一列所属用户。 */
  admin?: boolean
  /** 回收站：展示删除时间，操作为恢复 / 彻底删除。 */
  recycleMode?: boolean
  canUpdate: boolean
  canRevoke: boolean
  canDelete: boolean
  canRestore?: boolean
  canHardDelete?: boolean
  selectedRowKeys?: string[]
  onSelectionChange?: (ids: string[]) => void
  statusPendingId?: string
  onEdit?: (key: ApiKeyRow) => void
  onToggle: (key: ApiKeyRow, status: Status) => void
  onRevoke: (key: ApiKeyRow) => void
  onDelete: (key: ApiKeyRow) => void
  onRestore?: (key: ApiKeyRow) => void
  onHardDelete?: (key: ApiKeyRow) => void
}

function dataScopeText(key: ApiKeyRow) {
  if (key.data_scope_kind === 'custom') {
    return `${API_KEY_DATA_SCOPE_LABELS.custom}（${key.data_scope_dept_ids.length}）`
  }
  return API_KEY_DATA_SCOPE_LABELS[key.data_scope_kind]
}

/** 【分叉档 · 桌面】API Key 表格；自助/管理共用，管理端多「所属用户」列。 */
export function ApiKeyTable({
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
  selectedRowKeys,
  onSelectionChange,
  statusPendingId,
  onEdit,
  onToggle,
  onRevoke,
  onDelete,
  onRestore,
  onHardDelete,
}: Props) {
  if (error) {
    return <Alert type="error" message={error.message} showIcon />
  }

  const columns: TableProps<ApiKeyRow>['columns'] = [
    ...(admin
      ? [
          {
            title: '所属用户',
            dataIndex: 'username',
            width: 140,
            render: (value: string | null | undefined) => value || '—',
          },
        ]
      : []),
    { title: '名称', dataIndex: 'name', width: 180, ellipsis: true },
    {
      title: '令牌',
      dataIndex: 'token_masked',
      width: 190,
      render: (value: string) => <span style={{ fontFamily: 'monospace' }}>{value}</span>,
    },
    {
      title: '权限',
      key: 'scopes',
      width: 90,
      render: (_, key) => (
        <Tooltip
          title={<div style={{ whiteSpace: 'pre-line' }}>{key.scopes.join('\n')}</div>}
        >
          <span>{key.scopes.length} 项</span>
        </Tooltip>
      ),
    },
    {
      title: '数据范围',
      key: 'dataScope',
      width: 160,
      render: (_, key) => dataScopeText(key),
    },
    {
      title: '状态',
      key: 'state',
      width: 120,
      render: (_, key) => {
        const editable = !recycleMode && !isInvalidState(key.state) && canUpdate
        if (editable) {
          return (
            <StatusSwitch
              status={key.status}
              loading={statusPendingId === key.id}
              onChange={(status) => onToggle(key, status)}
            />
          )
        }
        return (
          <Tag color={API_KEY_STATE_COLORS[key.state]}>{API_KEY_STATE_LABELS[key.state]}</Tag>
        )
      },
    },
    {
      title: '过期时间',
      key: 'expiresAt',
      width: 190,
      render: (_, key) => {
        if (!key.expires_at) return '永久'
        return dayjs(key.expires_at).format('YYYY-MM-DD HH:mm')
      },
    },
    {
      title: '最近使用',
      dataIndex: 'last_used_at',
      width: 120,
      render: (value: string | null) => formatDate(value),
    },
    ...(recycleMode
      ? [
          {
            title: '删除时间',
            dataIndex: 'deleted_at',
            width: 170,
            render: (value: string | null) =>
              value ? dayjs(value).format('YYYY-MM-DD HH:mm') : '—',
          },
        ]
      : []),
    {
      title: '操作',
      key: 'actions',
      width: recycleMode ? 110 : 150,
      render: (_, key) => {
        if (recycleMode) {
          const actions = (
            <Space size={8}>
              {canRestore && onRestore && (
                <Tooltip title="恢复">
                  <Button
                    type="text"
                    icon={<IconRestore size={16} />}
                    onClick={() => onRestore(key)}
                  />
                </Tooltip>
              )}
              {canHardDelete && onHardDelete && (
                <Tooltip title="彻底删除">
                  <Button
                    type="text"
                    danger
                    icon={<IconTrashX size={16} />}
                    onClick={() => onHardDelete(key)}
                  />
                </Tooltip>
              )}
            </Space>
          )
          return canRestore || canHardDelete ? actions : '—'
        }

        const actions = (
          <Space size={8}>
            {onEdit && !isInvalidState(key.state) && (
              <Tooltip title="编辑">
                <Button
                  type="text"
                  icon={<IconEdit size={16} />}
                  onClick={() => onEdit(key)}
                />
              </Tooltip>
            )}
            {canRevoke && !isInvalidState(key.state) && (
              <Tooltip title="吊销：凭据立即失效，记录保留">
                <Button
                  type="text"
                  danger
                  icon={<IconShieldLock size={16} />}
                  onClick={() => onRevoke(key)}
                />
              </Tooltip>
            )}
            {canDelete && (
              <Tooltip title="删除：进入回收站，可恢复">
                <Button
                  type="text"
                  danger
                  icon={<IconTrash size={16} />}
                  onClick={() => onDelete(key)}
                />
              </Tooltip>
            )}
            {canHardDelete && onHardDelete && (
              <Tooltip title="彻底删除：物理删除，不可恢复">
                <Button
                  type="text"
                  danger
                  icon={<IconTrashX size={16} />}
                  onClick={() => onHardDelete(key)}
                />
              </Tooltip>
            )}
          </Space>
        )
        return onEdit || canRevoke || canDelete || canHardDelete ? actions : '—'
      },
    },
  ]

  return (
    <Table<ApiKeyRow>
      rowKey="id"
      rowSelection={onSelectionChange ? {
        selectedRowKeys,
        onChange: (keys) => onSelectionChange(keys.map(String)),
        hideSelectAll: true,
      } : undefined}
      size="small"
      loading={loading}
      columns={columns}
      dataSource={keys}
      pagination={false}
      scroll={{ x: 1250 }}
    />
  )
}
