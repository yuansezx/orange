import { Alert, Button, Space, Table, Tag, Tooltip } from 'antd'
import type { TableProps } from 'antd'
import dayjs from 'dayjs'
import type { MouseEvent } from 'react'

import { IconRestore, IconTrashX, SourceTag, UserAvatar } from '@shared/ui'

import { GROUP_STATUS_COLOR, GROUP_STATUS_LABEL } from '../constants'
import type { Group, GroupSortField, GroupStatus, SortOrder } from '../types'

interface Props {
  groups: Group[]
  loading: boolean
  error: Error | null
  total: number
  page: number
  pageSize: number
  recycleMode: boolean
  selectedRowKeys?: string[]
  canRestore: boolean
  canHardDelete: boolean
  onSelectionChange?: (ids: string[]) => void
  onView: (group: Group) => void
  onRestore: (group: Group) => void
  onHardDelete: (group: Group) => void
  onPageChange: (page: number, pageSize: number) => void
  sortBy: GroupSortField
  order: SortOrder
  onSortChange: (sortBy?: GroupSortField, order?: SortOrder) => void
}

const formatTime = (value: string | null) =>
  value ? dayjs(value).format('YYYY-MM-DD HH:mm:ss') : '-'

/** 管理侧协作组表格：含回收站视图；详情/恢复/彻底删除。 */
export function AdminGroupTable({
  groups,
  loading,
  error,
  total,
  page,
  pageSize,
  recycleMode,
  selectedRowKeys,
  canRestore,
  canHardDelete,
  onSelectionChange,
  onView,
  onRestore,
  onHardDelete,
  onPageChange,
  sortBy,
  order,
  onSortChange,
}: Props) {
  if (error) {
    return <Alert type="error" message={error.message} showIcon />
  }

  const withStop = (handler: () => void) => (event: MouseEvent) => {
    event.stopPropagation()
    handler()
  }

  const sortOrderOf = (field: GroupSortField): 'ascend' | 'descend' | null =>
    sortBy === field ? (order === 'asc' ? 'ascend' : 'descend') : null

  const columns: NonNullable<TableProps<Group>['columns']> = [
    {
      title: '组名',
      dataIndex: 'name',
      sorter: true,
      sortOrder: sortOrderOf('name'),
      render: (value: string) => <strong>{value}</strong>,
    },
    {
      title: '描述',
      dataIndex: 'description',
      ellipsis: true,
      render: (value: string | null) => value || '-',
    },
    {
      title: '群主',
      key: 'owner',
      render: (_, record) => {
        const name = record.owner.name ?? record.owner.id
        return record.owner.kind === 'group' ? (
          <SourceTag kind="group">{name}</SourceTag>
        ) : (
          <Space size={6}>
            <UserAvatar name={name} src={record.owner.avatar_url} size={20} />
            <span>{name}</span>
          </Space>
        )
      },
    },
    {
      title: '状态',
      dataIndex: 'status',
      render: (value: GroupStatus) => (
        <Tag color={GROUP_STATUS_COLOR[value]}>{GROUP_STATUS_LABEL[value]}</Tag>
      ),
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      sorter: true,
      sortOrder: sortOrderOf('created_at'),
      render: formatTime,
    },
    {
      title: '更新时间',
      dataIndex: 'updated_at',
      sorter: true,
      sortOrder: sortOrderOf('updated_at'),
      render: formatTime,
    },
    ...(recycleMode
      ? [{
          title: '删除时间',
          dataIndex: 'deleted_at',
          render: formatTime,
        }]
      : []),
  ]

  if (recycleMode) {
    columns.push({
      title: '操作',
      width: 96,
      render: (_, record) => (
        <Space size={4}>
          <Tooltip title={canRestore ? '恢复' : '无恢复权限'}>
            <span>
              <Button
                type="text"
                disabled={!canRestore}
                icon={<IconRestore size={16} />}
                onClick={withStop(() => onRestore(record))}
              />
            </span>
          </Tooltip>
          <Tooltip title={canHardDelete ? '彻底删除' : '无彻底删除权限'}>
            <span>
              <Button
                type="text"
                danger
                disabled={!canHardDelete}
                icon={<IconTrashX size={16} />}
                onClick={withStop(() => onHardDelete(record))}
              />
            </span>
          </Tooltip>
        </Space>
      ),
    })
  }

  return (
    <Table
      rowKey="id"
      rowSelection={recycleMode && onSelectionChange ? {
        selectedRowKeys,
        onChange: (keys) => onSelectionChange(keys.map(String)),
        hideSelectAll: true,
      } : undefined}
      loading={loading}
      columns={columns}
      dataSource={groups}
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
          current.field as GroupSortField,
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
