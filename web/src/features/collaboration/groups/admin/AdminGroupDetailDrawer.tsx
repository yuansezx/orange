import {
  Alert,
  Button,
  Descriptions,
  Space,
  Spin,
  Table,
  Tabs,
  Tag,
  Typography,
} from 'antd'
import type { TableProps } from 'antd'
import dayjs from 'dayjs'
import type { ReactNode } from 'react'

import { getModuleGroupRoute } from '@shared/navigation'
import {
  DetailDrawer,
  IconRestore,
  IconTrashX,
  SourceTag,
  UserAvatar,
} from '@shared/ui'

import {
  GROUP_ROLE_COLOR,
  GROUP_ROLE_LABEL,
  GROUP_STATUS_COLOR,
  GROUP_STATUS_LABEL,
} from '../constants'
import {
  useAdminGroup,
  useAdminGroupMembers,
  useAdminGroupResourceSummary,
} from '../hooks'
import type {
  Group,
  GroupMemberList,
  GroupResourceSummary,
  GroupResourceSummaryItem,
  GroupRole,
} from '../types'

interface Props {
  open: boolean
  groupId?: string
  canRestore: boolean
  canHardDelete: boolean
  onClose: () => void
  onRestore: (group: Group) => void
  onHardDelete: (group: Group) => void
}

const formatTime = (value: string | null) =>
  value ? dayjs(value).format('YYYY-MM-DD HH:mm:ss') : '-'

interface MemberRow {
  key: string
  name: string
  avatar?: ReactNode
  isGroupOwner?: boolean
  role: GroupRole
  joined: string | null
}

/** 管理侧组详情：概览 + 成员 + 资源汇总（不依赖组成员能力）。 */
export function AdminGroupDetailDrawer({
  open,
  groupId,
  canRestore,
  canHardDelete,
  onClose,
  onRestore,
  onHardDelete,
}: Props) {
  const { data, isLoading, error } = useAdminGroup(open ? groupId : undefined)
  const members = useAdminGroupMembers(open ? groupId : undefined)
  const resources = useAdminGroupResourceSummary(open ? groupId : undefined)

  return (
    <DetailDrawer
      open={open}
      title={data ? `协作组详情 · ${data.name}` : '协作组详情'}
      onClose={onClose}
    >
      {isLoading ? (
        <Spin />
      ) : error ? (
        <Alert type="error" showIcon message={error.message} />
      ) : data ? (
        <>
          {data.deleted_at && (
            <Alert
              type="warning"
              showIcon
              style={{ marginBottom: 16 }}
              message="该组已解散"
              description="恢复会复活组及随解散级联软删的成员 / 关系；彻底删除不可恢复。"
              action={
                <Space direction="vertical">
                  <Button
                    size="small"
                    disabled={!canRestore}
                    icon={<IconRestore size={14} />}
                    onClick={() => onRestore(data)}
                  >
                    恢复
                  </Button>
                  <Button
                    size="small"
                    danger
                    disabled={!canHardDelete}
                    icon={<IconTrashX size={14} />}
                    onClick={() => onHardDelete(data)}
                  >
                    彻底删除
                  </Button>
                </Space>
              }
            />
          )}
          <Tabs
            items={[
              {
                key: 'overview',
                label: '概览',
                children: <AdminGroupOverview group={data} />,
              },
              {
                key: 'members',
                label: '成员',
                children: (
                  <AdminGroupMembers
                    data={members.data}
                    isLoading={members.isLoading}
                    error={members.error}
                  />
                ),
              },
              {
                key: 'resources',
                label: '资源',
                children: (
                  <AdminGroupResources
                    data={resources.data}
                    isLoading={resources.isLoading}
                    error={resources.error}
                  />
                ),
              },
            ]}
          />
        </>
      ) : null}
    </DetailDrawer>
  )
}

function AdminGroupOverview({ group }: { group: Group }) {
  return (
    <Descriptions column={1} bordered size="small">
      <Descriptions.Item label="组 ID">
        <Typography.Text copyable={{ text: group.id }}>{group.id}</Typography.Text>
      </Descriptions.Item>
      <Descriptions.Item label="组名">{group.name}</Descriptions.Item>
      <Descriptions.Item label="描述">{group.description || '-'}</Descriptions.Item>
      <Descriptions.Item label="群主">
        {group.owner.kind === 'group' ? (
          <SourceTag kind="group">
            {group.owner.name ?? group.owner.id}
          </SourceTag>
        ) : (
          <Space size={6}>
            <UserAvatar
              name={group.owner.name ?? group.owner.id}
              src={group.owner.avatar_url}
              size={20}
            />
            <span>{group.owner.name ?? group.owner.id}</span>
          </Space>
        )}
      </Descriptions.Item>
      <Descriptions.Item label="状态">
        <Tag color={GROUP_STATUS_COLOR[group.status]}>
          {GROUP_STATUS_LABEL[group.status]}
        </Tag>
      </Descriptions.Item>
      <Descriptions.Item label="创建时间">{formatTime(group.created_at)}</Descriptions.Item>
      <Descriptions.Item label="更新时间">{formatTime(group.updated_at)}</Descriptions.Item>
      <Descriptions.Item label="删除时间">{formatTime(group.deleted_at)}</Descriptions.Item>
    </Descriptions>
  )
}

function AdminGroupMembers({
  data,
  isLoading,
  error,
}: {
  data?: GroupMemberList
  isLoading: boolean
  error: Error | null
}) {
  if (error) {
    return <Alert type="error" showIcon message={error.message} />
  }
  if (isLoading) {
    return <Spin />
  }

  const rows: MemberRow[] = data
    ? [
        {
          key: 'owner',
          name: data.owner.name ?? data.owner.id,
          avatar: data.owner.kind === 'user'
            ? (
              <UserAvatar
                name={data.owner.name ?? data.owner.id}
                src={data.owner.avatar_url}
                size={20}
              />
            )
            : undefined,
          isGroupOwner: data.owner.kind === 'group',
          role: 'owner',
          joined: null,
        },
        ...data.members.map((member) => {
          const name = member.user
            ? (member.user.nickname || member.user.username)
            : member.user_id
          return {
            key: member.id,
            name,
            avatar: member.user
              ? <UserAvatar name={name} src={member.user.avatar_url} size={20} />
              : undefined,
            role: member.role,
            joined: member.created_at,
          }
        }),
      ]
    : []

  const columns: TableProps<MemberRow>['columns'] = [
    {
      title: '用户',
      dataIndex: 'name',
      render: (name: string, record) =>
        record.isGroupOwner ? (
          <SourceTag kind="group">{name}</SourceTag>
        ) : (
          <Space size={6}>
            {record.avatar}
            <span>{name}</span>
          </Space>
        ),
    },
    {
      title: '角色',
      dataIndex: 'role',
      width: 110,
      render: (role: GroupRole) => (
        <Tag color={GROUP_ROLE_COLOR[role]}>{GROUP_ROLE_LABEL[role]}</Tag>
      ),
    },
    {
      title: '加入时间',
      dataIndex: 'joined',
      width: 170,
      render: (value: string | null) => formatTime(value),
    },
  ]

  return (
    <Table<MemberRow>
      rowKey="key"
      size="small"
      loading={isLoading}
      columns={columns}
      dataSource={rows}
      pagination={false}
      locale={{ emptyText: '暂无成员' }}
    />
  )
}

function AdminGroupResources({
  data,
  isLoading,
  error,
}: {
  data?: GroupResourceSummary
  isLoading: boolean
  error: Error | null
}) {
  if (error) {
    return <Alert type="error" showIcon message={error.message} />
  }
  if (isLoading) {
    return <Spin />
  }

  const columns: TableProps<GroupResourceSummaryItem>['columns'] = [
    {
      title: '模块',
      dataIndex: 'module_code',
      render: (value: string) => getModuleGroupRoute(value)?.label ?? value,
    },
    { title: '资源数', dataIndex: 'count', width: 100 },
  ]

  return (
    <Space direction="vertical" size={12} style={{ width: '100%' }}>
      <Typography.Text type="secondary">
        汇总各业务模块归入本组的资源数量；具体资源在对应模块内查看。
      </Typography.Text>
      <Typography.Text>
        共 <Typography.Text strong>{data?.total ?? 0}</Typography.Text> 个资源
      </Typography.Text>
      <Table<GroupResourceSummaryItem>
        rowKey="module_code"
        size="small"
        columns={columns}
        dataSource={data?.modules ?? []}
        pagination={false}
        locale={{ emptyText: '暂无资源' }}
      />
    </Space>
  )
}
