import { Alert, Button, Empty, Space, Table, Typography } from 'antd'
import type { TableProps } from 'antd'
import { useNavigate } from 'react-router-dom'

import { getModuleGroupRoute } from '@shared/navigation'

import { useGroupResourceSummary } from '../hooks'
import type { Group, GroupResourceSummaryItem } from '../types'

interface Props {
  group: Group
}

/**
 * 组内资源汇总：collaboration 只持有类型化引用，不存名称等内容；
 * 具体资源与操作入口都在各业务模块内。
 */
export function ResourcePanel({ group }: Props) {
  const navigate = useNavigate()
  const { data, isLoading, error } = useGroupResourceSummary(group.id)

  if (error) {
    return <Alert type="error" showIcon message={error.message} />
  }

  const columns: TableProps<GroupResourceSummaryItem>['columns'] = [
    {
      title: '模块',
      dataIndex: 'module_code',
      render: (value: string) =>
        getModuleGroupRoute(value)?.label ?? value,
    },
    {
      title: '资源数',
      dataIndex: 'count',
    },
    {
      title: '操作',
      key: 'action',
      width: 90,
      render: (_, record) => {
        const route = getModuleGroupRoute(record.module_code)?.groupListRoute
        if (!route) return '—'
        return (
          <Button
            type="link"
            size="small"
            onClick={() => navigate(route(group.id))}
          >
            查看
          </Button>
        )
      },
    },
  ]

  return (
    <Space direction="vertical" size={12} style={{ width: '100%' }}>
      <Typography.Text type="secondary">
        汇总各业务模块归入本组的资源数量；点「查看」进入对应模块的组内列表。
      </Typography.Text>
      <Typography.Text>
        共 <Typography.Text strong>{data?.total ?? 0}</Typography.Text> 个资源
      </Typography.Text>
      <Table<GroupResourceSummaryItem>
        rowKey="module_code"
        size="small"
        loading={isLoading}
        columns={columns}
        dataSource={data?.modules ?? []}
        pagination={false}
        locale={{ emptyText: <Empty description="暂无资源（业务模块接入后会出现在这里）" /> }}
      />
    </Space>
  )
}
