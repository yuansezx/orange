import { useState } from 'react'
import {
  Button,
  Card,
  Empty,
  Input,
  List,
  Pagination,
  Space,
  Tag,
  theme,
  Typography,
} from 'antd'

import { IconPlus, IconUsers } from '@shared/ui'

import {
  GROUP_ROLE_COLOR,
  GROUP_ROLE_LABEL,
  GROUP_STATUS_COLOR,
  GROUP_STATUS_LABEL,
} from '../constants'
import type { Group } from '../types'
import { CreateGroupModal } from './CreateGroupModal'

interface Props {
  groups: Group[]
  total: number
  loading: boolean
  page: number
  pageSize: number
  selectedId?: string
  keyword: string
  canCreate: boolean
  onSearch: (keyword: string) => void
  onPageChange: (page: number) => void
  onSelect: (groupId: string) => void
  onCreated: (group: Group) => void
}

export function GroupListPanel({
  groups,
  total,
  loading,
  page,
  pageSize,
  selectedId,
  keyword,
  canCreate,
  onSearch,
  onPageChange,
  onSelect,
  onCreated,
}: Props) {
  const { token } = theme.useToken()
  const [createOpen, setCreateOpen] = useState(false)

  return (
    <Card
      title={<Space><IconUsers size={18} />协作组</Space>}
      extra={canCreate ? (
        <Button type="primary" size="small" icon={<IconPlus size={16} />}
                onClick={() => setCreateOpen(true)}>
          新建
        </Button>
      ) : null}
      styles={{ body: { paddingTop: 12 } }}
    >
      <Input.Search
        key={keyword}
        defaultValue={keyword}
        onChange={(event) => {
          if (!event.target.value) onSearch('')
        }}
        onSearch={(value) => onSearch(value.trim())}
        placeholder="搜索组名"
        allowClear
        style={{ marginBottom: 12 }}
      />

      <List
        loading={loading}
        dataSource={groups}
        locale={{
          emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE}
                            description={keyword ? '没有匹配的协作组' : '还没有协作组'} />,
        }}
        renderItem={(group) => {
          const selected = group.id === selectedId
          return (
            <List.Item
              onClick={() => onSelect(group.id)}
              style={{
                cursor: 'pointer',
                padding: '10px 12px',
                borderRadius: token.borderRadius,
                background: selected ? token.colorPrimaryBg : undefined,
              }}
            >
              <List.Item.Meta
                title={(
                  <Space size={6} wrap>
                    <span>{group.name}</span>
                    <Tag color={GROUP_STATUS_COLOR[group.status]}>
                      {GROUP_STATUS_LABEL[group.status]}
                    </Tag>
                  </Space>
                )}
                description={(
                  <Space size={6} wrap>
                    {group.my_role && (
                      <Tag color={GROUP_ROLE_COLOR[group.my_role]}>
                        {GROUP_ROLE_LABEL[group.my_role]}
                      </Tag>
                    )}
                    <Typography.Text type="secondary">
                      群主：{group.owner.name ?? group.owner.id}
                    </Typography.Text>
                  </Space>
                )}
              />
            </List.Item>
          )
        }}
      />

      {total > pageSize && (
        <Pagination
          size="small"
          current={page}
          pageSize={pageSize}
          total={total}
          showSizeChanger={false}
          onChange={onPageChange}
          style={{ marginTop: 12, textAlign: 'center' }}
        />
      )}

      <CreateGroupModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={(group) => {
          setCreateOpen(false)
          onCreated(group)
        }}
      />
    </Card>
  )
}

