import { Alert, Button, Space, Table, Tooltip } from 'antd'
import type { TableProps } from 'antd'
import dayjs from 'dayjs'
import type { MouseEvent } from 'react'

import { IconEdit, IconKey, IconRestore, IconShieldLock, IconTrash, IconTrashX } from '@shared/ui'

import { StatusSwitch } from '../../../components/StatusSwitch'
import { USER_TYPE_LABELS } from '../../constants'
import type { UserListItem, UserSortField, UserTableProps, UserType } from '../../types'

/**
 * 【分叉档 · 桌面】—— 宽表格在窄屏不可用，故与移动端拆开。
 * 只负责"渲染 + 分页"，取数在 UserPage；点行看详情，操作列按钮已 stopPropagation。
 */
export function UserTable({
  users,
  loading,
  error,
  total,
  page,
  pageSize,
  selectedRowKeys,
  onSelectionChange,
  recycleMode,
  selfId,
  canResetPassword,
  canManageRoles,
  onResetPassword,
  onManageRoles,
  onView,
  onEdit,
  onDelete,
  onRestore,
  onHardDelete,
  statusPendingId,
  onStatusChange,
  onPageChange,
  sortBy,
  order,
  onSortChange,
}: UserTableProps) {
  if (error) {
    return <Alert type="error" message={error.message} showIcon />
  }

  const withStop = (handler: () => void) => (event: MouseEvent) => {
    event.stopPropagation()
    handler()
  }

  const sortOrderOf = (field: UserSortField): 'ascend' | 'descend' | null =>
    sortBy === field ? (order === 'asc' ? 'ascend' : 'descend') : null

  const recycleColumns: NonNullable<TableProps<UserListItem>['columns']> = recycleMode
    ? [
        {
          title: '删除时间',
          dataIndex: 'deleted_at',
          render: (value: string | null) =>
            value ? dayjs(value).format('YYYY-MM-DD HH:mm:ss') : '-',
        },
        {
          title: '删除人',
          key: 'deleted_by',
          render: (_, record) => record.deleted_by?.username ?? '-',
        },
      ]
    : []

  const columns: TableProps<UserListItem>['columns'] = [
    { title: '用户名', dataIndex: 'username', sorter: true, sortOrder: sortOrderOf('username') },
    { title: '昵称', dataIndex: 'nickname', sorter: true, sortOrder: sortOrderOf('nickname') },
    { title: '邮箱', dataIndex: 'email' },
    { title: '手机号', dataIndex: 'phone' },
    {
      title: '类型',
      dataIndex: 'user_type',
      render: (value) => USER_TYPE_LABELS[value as UserType] ?? value,
    },
    {
      title: '状态',
      dataIndex: 'status',
      render: (_, record) => {
        const selfSuperAdmin = record.user_type === 'super_admin' && record.id === selfId
        return (
          <StatusSwitch
            status={record.status}
            disabled={recycleMode || selfSuperAdmin}
            disabledReason={
              selfSuperAdmin ? '超级管理员不能停用自己（请先创建日常管理员）' : undefined
            }
            loading={statusPendingId === record.id}
            onChange={(status) => onStatusChange(record, status)}
          />
        )
      },
    },
    {
      title: '创建人',
      key: 'created_by',
      render: (_, record) => record.created_by?.username ?? '-',
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      sorter: true,
      sortOrder: sortOrderOf('created_at'),
      render: (value) => (value ? dayjs(value).format('YYYY-MM-DD HH:mm:ss') : '-'),
    },
    ...recycleColumns,
    {
      title: '操作',
      width: recycleMode ? 100 : 200,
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
              <Tooltip title={canManageRoles ? '管理角色' : '无分配角色权限'}>
                <span>
                  <Button
                    type="text"
                    disabled={!canManageRoles}
                    icon={<IconShieldLock size={16} />}
                    onClick={withStop(() => onManageRoles(record))}
                  />
                </span>
              </Tooltip>
              <Tooltip
                title={
                  !canResetPassword
                    ? '无重置密码权限'
                    : record.id === selfId
                      ? '不能重置自己的密码，请使用「修改密码」'
                      : '重置密码'
                }
              >
                <span>
                  <Button
                    type="text"
                    disabled={!canResetPassword || record.id === selfId}
                    icon={<IconKey size={16} />}
                    onClick={withStop(() => onResetPassword(record))}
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
    <Table
      rowKey="id"
      rowSelection={onSelectionChange ? {
        selectedRowKeys,
        onChange: (keys) => onSelectionChange(keys.map(String)),
        hideSelectAll: true,
      } : undefined}
      loading={loading}
      columns={columns}
      dataSource={users}
      scroll={{ x: 'max-content' }}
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
          current.field as UserSortField,
          current.order === 'ascend' ? 'asc' : 'desc',
        )
      }}
      pagination={{
        current: page,
        pageSize,
        total,
        showSizeChanger: true,
        showTotal: (count) => `共 ${count} 条`,
        onChange: onPageChange,
      }}
    />
  )
}
