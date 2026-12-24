import { useState } from 'react'
import dayjs from 'dayjs'
import {
  Button,
  Card,
  Empty,
  Input,
  List,
  Pagination,
  Space,
  Tabs,
  Tag,
  Typography,
} from 'antd'
import { useNavigate, useOutletContext } from 'react-router-dom'

import * as api from './api'
import { DiscoverGroupDrawer } from './components/DiscoverGroupDrawer'
import { JoinGroupModal } from './components/JoinGroupModal'
import { OwnerLabel } from './components/OwnerLabel'
import {
  GROUP_STATUS_COLOR,
  GROUP_STATUS_LABEL,
  JOIN_MODE_COLOR,
  JOIN_MODE_LABEL,
  JOIN_REQUEST_STATUS_COLOR,
  JOIN_REQUEST_STATUS_LABEL,
} from './constants'
import {
  useCollabMutation,
  useDiscoverGroups,
  useMyJoinRequests,
} from './hooks'
import type {
  CollabWorkspaceContext,
  GroupJoinRequest,
  GroupPreview,
} from './types'

const PAGE_SIZE = 10

/** 发现协作组：搜索 / 浏览可发现组 + 我的入组申请。 */
export default function DiscoverGroupsPage() {
  const { basePath } = useOutletContext<CollabWorkspaceContext>()

  return (
    <Card title="发现协作组">
      <Tabs
        defaultActiveKey="discover"
        items={[
          {
            key: 'discover',
            label: '发现协作组',
            children: <DiscoverTab basePath={basePath} />,
          },
          {
            key: 'mine',
            label: '我的申请',
            children: <MyJoinRequestsTab />,
          },
        ]}
      />
    </Card>
  )
}

function DiscoverTab({ basePath }: { basePath: string }) {
  const navigate = useNavigate()
  const [keyword, setKeyword] = useState('')
  const [page, setPage] = useState(1)
  const [joining, setJoining] = useState<GroupPreview | null>(null)
  const [detailGroupId, setDetailGroupId] = useState<string | null>(null)

  const { data, isLoading } = useDiscoverGroups({
    page,
    page_size: PAGE_SIZE,
    keyword: keyword || undefined,
  })
  // 我的待审批申请：用于展示「申请待审批」与取消入口
  const { data: myPending = [] } = useMyJoinRequests('pending')
  const pendingByGroup = new Map(myPending.map((item) => [item.group_id, item]))

  const cancel = useCollabMutation(
    (vars: { groupId: string; requestId: string }) =>
      api.cancelJoinRequest(vars.groupId, vars.requestId),
    { successMessage: '已取消申请' },
  )
  const joinDirect = useCollabMutation(
    (groupId: string) => api.joinGroup(groupId),
    { successMessage: '已加入协作组' },
  )

  const groups = data?.data ?? []
  const total = data?.total ?? 0
  const openDetail = (group: GroupPreview) => setDetailGroupId(group.id)

  const renderActions = (group: GroupPreview) => {
    if (group.is_member) {
      return [
        <Button key="open" size="small" type="primary"
                onClick={() => navigate(`${basePath}/${group.id}`)}>
          打开
        </Button>,
      ]
    }
    const pending = pendingByGroup.get(group.id)
    if (pending) {
      return [
        <Button key="cancel" size="small" danger
                loading={cancel.isPending && cancel.variables?.requestId === pending.id}
                onClick={() => cancel.mutate({
                  groupId: group.id,
                  requestId: pending.id,
                })}>
          取消申请
        </Button>,
      ]
    }
    if (group.status === 'archived' || group.join_mode === 'disabled') {
      return [
        <Button key="closed" size="small" disabled>
          暂不开放加入
        </Button>,
      ]
    }
    if (group.join_mode === 'direct') {
      return [
        <Button key="join" size="small" type="primary"
                loading={joinDirect.isPending && joinDirect.variables === group.id}
                onClick={() => joinDirect.mutate(group.id)}>
          加入
        </Button>,
      ]
    }
    return [
      <Button key="apply" size="small" type="primary"
              onClick={() => setJoining(group)}>
        申请加入
      </Button>,
    ]
  }

  return (
    <Space direction="vertical" size={12} style={{ width: '100%' }}>
      <Input.Search
        key={keyword}
        defaultValue={keyword}
        allowClear
        placeholder="搜索组名 / 描述"
        onChange={(event) => {
          if (!event.target.value) {
            setKeyword('')
            setPage(1)
          }
        }}
        onSearch={(value) => {
          setKeyword(value.trim())
          setPage(1)
        }}
      />

      <List
        loading={isLoading}
        dataSource={groups}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={keyword ? '没有匹配的协作组' : '暂无公开的协作组'}
            />
          ),
        }}
        renderItem={(group) => (
          <List.Item actions={renderActions(group)}>
            <List.Item.Meta
              title={(
                <Space size={6} wrap>
                  <Typography.Link onClick={() => openDetail(group)}>
                    {group.name}
                  </Typography.Link>
                  <Tag color={JOIN_MODE_COLOR[group.join_mode]}>
                    {JOIN_MODE_LABEL[group.join_mode]}
                  </Tag>
                  {group.status !== 'active' && (
                    <Tag color={GROUP_STATUS_COLOR[group.status]}>
                      {GROUP_STATUS_LABEL[group.status]}
                    </Tag>
                  )}
                  {group.is_member && <Tag color="green">已在组内</Tag>}
                  {pendingByGroup.has(group.id) && <Tag color="gold">申请待审批</Tag>}
                </Space>
              )}
              description={(
                <Space direction="vertical" size={2}>
                  {group.description && <Typography.Text>{group.description}</Typography.Text>}
                  <div style={{
                    display: 'flex',
                    alignItems: 'center',
                    flexWrap: 'wrap',
                    gap: 6,
                  }}>
                    <Typography.Text type="secondary" style={{ lineHeight: '18px' }}>
                      群主：
                    </Typography.Text>
                    <OwnerLabel owner={group.owner} size={18} secondary />
                    <Typography.Text type="secondary" style={{ lineHeight: '18px' }}>
                      · {group.member_count} 名成员
                    </Typography.Text>
                  </div>
                </Space>
              )}
            />
          </List.Item>
        )}
      />

      {total > PAGE_SIZE && (
        <Pagination
          size="small"
          current={page}
          pageSize={PAGE_SIZE}
          total={total}
          onChange={setPage}
        />
      )}

      <JoinGroupModal
        group={joining}
        onClose={() => setJoining(null)}
      />
      <DiscoverGroupDrawer
        groupId={detailGroupId ?? undefined}
        open={detailGroupId !== null}
        onClose={() => setDetailGroupId(null)}
      />
    </Space>
  )
}

function MyJoinRequestsTab() {
  const { data = [], isLoading } = useMyJoinRequests()
  const cancel = useCollabMutation(
    (vars: { groupId: string; requestId: string }) =>
      api.cancelJoinRequest(vars.groupId, vars.requestId),
    { successMessage: '已取消申请' },
  )

  if (!isLoading && data.length === 0) {
    return <Empty description="还没有提交过入组申请" />
  }

  return (
    <List
      loading={isLoading}
      dataSource={data}
      renderItem={(request: GroupJoinRequest) => (
        <List.Item
          actions={request.status === 'pending' ? [
            <Button key="cancel" size="small" danger
                    loading={cancel.isPending
                      && cancel.variables?.requestId === request.id}
                    onClick={() => cancel.mutate({
                      groupId: request.group_id,
                      requestId: request.id,
                    })}>
              取消
            </Button>,
          ] : []}
        >
          <List.Item.Meta
            title={(
              <Space size={6} wrap>
                <span>{request.group?.name ?? request.group_id}</span>
                <Tag color={JOIN_REQUEST_STATUS_COLOR[request.status]}>
                  {JOIN_REQUEST_STATUS_LABEL[request.status]}
                </Tag>
              </Space>
            )}
            description={(
              <Space direction="vertical" size={2}>
                <Typography.Text type="secondary">
                  申请时间：{dayjs(request.created_at).format('YYYY-MM-DD HH:mm')}
                </Typography.Text>
                {request.message && <Typography.Text>{request.message}</Typography.Text>}
                {request.invalid_reason && (
                  <Typography.Text type="danger">
                    失效原因：{request.invalid_reason}
                  </Typography.Text>
                )}
              </Space>
            )}
          />
        </List.Item>
      )}
    />
  )
}
