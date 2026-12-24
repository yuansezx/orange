import { Alert, Button, Space, Table, Tooltip } from 'antd'
import type { TableProps } from 'antd'
import dayjs from 'dayjs'
import type { MouseEvent } from 'react'

import { IconEdit, IconRestore, IconTrash, IconTrashX, IconUsers } from '@shared/ui'

import { StatusSwitch } from '../../../components/StatusSwitch'
import { DATA_SCOPE_LABELS } from '../../../constants'
import type { SortOrder, Status } from '../../../types'
import type { RoleListItem, RoleSortField } from '../../types'

interface Props {
  roles: RoleListItem[]
  loading: boolean
  error: Error | null
  onView: (role: RoleListItem) => void
  onEdit: (role: RoleListItem) => void
  onDelete: (role: RoleListItem) => void
  canViewMembers: boolean
  onViewMembers: (role: RoleListItem) => void
  recycleMode?: boolean
  onRestore: (role: RoleListItem) => void
  onHardDelete: (role: RoleListItem) => void
  total: number
  page: number
  pageSize: number
  selectedRowKeys?: string[]
  onSelectionChange?: (keys: string[]) => void
  onPageChange: (page: number, pageSize: number) => void
  statusPendingId?: string
  onStatusChange: (role: RoleListItem, status: Status) => void
  sortBy: RoleSortField
  order: SortOrder
  /** 清空排序时传 undefined，回到后端默认（code asc）。 */
  onSortChange: (sortBy: RoleSortField | undefined, order: SortOrder | undefined) => void
}

/** 【分叉档 · 桌面】角色表格：**点行看详情**，操作列按钮已 stopPropagation；取数与弹层在 RolePage。 */
export function RoleTable({
  roles,
  loading,
  error,
  onView,
  onEdit,
  onDelete,
  canViewMembers,
  onViewMembers,
  recycleMode,
  onRestore,
  onHardDelete,
  total,
  page,
  pageSize,
  selectedRowKeys,
  onSelectionChange,
  onPageChange,
  statusPendingId,
  onStatusChange,
  sortBy,
  order,
  onSortChange,
}: Props) {
  if (error) {
    return <Alert type="error" message={error.message} showIcon />
  }

  // 操作按钮点击不应冒泡到行（否则会同时打开详情）
  const withStop = (handler: () => void) => (event: MouseEvent) => {
    event.stopPropagation()
    handler()
  }

  const sortOrderOf = (field: RoleSortField): 'ascend' | 'descend' | null =>
    sortBy === field ? (order === 'asc' ? 'ascend' : 'descend') : null

  const recycleColumns: NonNullable<TableProps<RoleListItem>['columns']> = recycleMode
    ? [
        {
          title: '删除时间',
          dataIndex: 'deleted_at',
          width: 170,
          render: (value: string | null) =>
            value ? dayjs(value).format('YYYY-MM-DD HH:mm:ss') : '-',
        },
        {
          title: '删除人',
          key: 'deleted_by',
          width: 120,
          render: (_, record) => record.deleted_by?.username ?? '-',
        },
      ]
    : []

  const columns: TableProps<RoleListItem>['columns'] = [
    {
      title: '角色标识',
      dataIndex: 'code',
      width: 200,
      sorter: true,
      sortOrder: sortOrderOf('code'),
    },
    { title: '名称', dataIndex: 'name', width: 200, sorter: true, sortOrder: sortOrderOf('name') },
    {
      title: '数据范围',
      dataIndex: 'data_scope',
      width: 130,
      render: (value: RoleListItem['data_scope']) => DATA_SCOPE_LABELS[value],
    },
    {
      title: '状态',
      dataIndex: 'status',
      width: 100,
      render: (_, record) => (
        <StatusSwitch
          status={record.status}
          disabled={recycleMode}
          loading={statusPendingId === record.id}
          onChange={(status) => onStatusChange(record, status)}
        />
      ),
    },
    { title: '描述', dataIndex: 'description', ellipsis: true },
    {
      title: '创建人',
      key: 'created_by',
      width: 120,
      render: (_, record) => record.created_by?.username ?? '-',
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      width: 170,
      sorter: true,
      sortOrder: sortOrderOf('created_at'),
      render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm:ss'),
    },
    ...recycleColumns,
    {
      title: '操作',
      width: recycleMode ? 100 : 160,
      render: (_, record) => (
        <Space size={8}>
          {recycleMode ? (
            <>
              <Tooltip title="恢复">
                <Button
                  type="text"
                  icon={<IconRestore size={16} />}
                  onClick={withStop(() => onRestore(record))}
                />
              </Tooltip>
              <Tooltip title="彻底删除">
                <Button
                  type="text"
                  danger
                  icon={<IconTrashX size={16} />}
                  onClick={withStop(() => onHardDelete(record))}
                />
              </Tooltip>
            </>
          ) : (
            <>
              <Tooltip title="编辑">
                <Button
                  type="text"
                  icon={<IconEdit size={16} />}
                  onClick={withStop(() => onEdit(record))}
                />
              </Tooltip>
              <Tooltip title={canViewMembers ? '成员' : '无成员查看权限'}>
                <span>
                  <Button
                    type="text"
                    disabled={!canViewMembers}
                    icon={<IconUsers size={16} />}
                    onClick={withStop(() => onViewMembers(record))}
                  />
                </span>
              </Tooltip>
              <Tooltip title="删除">
                <Button
                  type="text"
                  danger
                  icon={<IconTrash size={16} />}
                  onClick={withStop(() => onDelete(record))}
                />
              </Tooltip>
            </>
          )}
        </Space>
      ),
    },
  ]

  return (
    <Table<RoleListItem>
      rowKey="id"
      rowSelection={onSelectionChange ? {
        selectedRowKeys,
        onChange: (keys) => onSelectionChange(keys.map(String)),
        hideSelectAll: true,
      } : undefined}
      loading={loading}
      columns={columns}
      dataSource={roles}
      scroll={{ x: 'max-content' }}
      pagination={{
        current: page,
        pageSize,
        total,
        showSizeChanger: true,
        showTotal: (count) => `共 ${count} 条`,
        onChange: onPageChange,
      }}
      onRow={(record) => ({
        onClick: (event) => {
          if ((event.target as HTMLElement).closest('.ant-table-selection-column')) return
          onView(record)
        },
        style: { cursor: 'pointer' },
      })}
      onChange={(_, __, sorter, extra) => {
        if (extra.action !== 'sort') return
        const current = Array.isArray(sorter) ? sorter[0] : sorter
        if (!current?.order) {
          onSortChange(undefined, undefined)
          return
        }
        onSortChange(
          current.field as RoleSortField,
          current.order === 'ascend' ? 'asc' : 'desc',
        )
      }}
    />
  )
}
