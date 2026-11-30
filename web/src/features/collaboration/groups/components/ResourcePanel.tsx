import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import dayjs from 'dayjs'
import { Alert, Empty, Space, Table, Tag, Typography } from 'antd'
import type { TableProps } from 'antd'

import { getResourceRoute } from '@shared/navigation'
import { userChoiceLabel } from '@shared/ui'

import { useGroupResources } from '../hooks'
import type { Group, GroupResource } from '../types'

interface Props {
  group: Group
}

/**
 * 组内资源一览（治理视图）：平台只存 `(module, type, id)` 引用，
 * 名称可点跳转由各模块注册的详情路由决定。
 */
export function ResourcePanel({ group }: Props) {
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const pageSize = 20
  const { data, isLoading, error } = useGroupResources(group.id, {
    page,
    page_size: pageSize,
  })

  if (error) {
    return <Alert type="error" showIcon message={error.message} />
  }

  const columns: TableProps<GroupResource>['columns'] = [
    {
      title: '名称',
      dataIndex: 'name',
      render: (name: string, record) => {
        const route = getResourceRoute(record.module_code, record.resource_type)?.route
        return route
          ? <Typography.Link onClick={() => navigate(route(record.resource_id))}>{name}</Typography.Link>
          : name
      },
    },
    {
      title: '类型',
      key: 'type',
      render: (_, record) => {
        const label = getResourceRoute(record.module_code, record.resource_type)?.label
          ?? record.resource_type
        return (
          <Space size={4} wrap>
            <Tag>{record.module_code}</Tag>
            <Tag>{label}</Tag>
          </Space>
        )
      },
    },
    {
      title: '创建人',
      key: 'creator',
      render: (_, record) => (record.creator
        ? userChoiceLabel(record.creator.username, record.creator.nickname)
        : '—'),
    },
    {
      title: '创建时间',
      dataIndex: 'resource_created_at',
      render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm'),
    },
  ]

  return (
    <Space direction="vertical" size={12} style={{ width: '100%' }}>
      <Typography.Text type="secondary">
        汇总各业务模块归入本组的资源；点名称跳到对应模块详情。
      </Typography.Text>
      <Table<GroupResource>
        rowKey="id"
        size="small"
        loading={isLoading}
        columns={columns}
        dataSource={data?.data ?? []}
        locale={{ emptyText: <Empty description="暂无资源（业务模块接入后会出现在这里）" /> }}
        pagination={{
          current: page,
          pageSize,
          total: data?.total ?? 0,
          showSizeChanger: false,
          onChange: setPage,
        }}
      />
    </Space>
  )
}
