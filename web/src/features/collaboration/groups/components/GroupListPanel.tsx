import { useState } from 'react'
import {
  App,
  Button,
  Card,
  Empty,
  Form,
  Input,
  List,
  Modal,
  Pagination,
  Space,
  Tag,
  theme,
  Typography,
} from 'antd'

import { IconPlus, IconUsers } from '@shared/ui'

import * as api from '../api'
import {
  GROUP_ROLE_COLOR,
  GROUP_ROLE_LABEL,
  GROUP_STATUS_COLOR,
  GROUP_STATUS_LABEL,
} from '../constants'
import { useCollabMutation } from '../hooks'
import type { CreateGroupBody, Group } from '../types'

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
                      Owner：{group.owner.name ?? group.owner.id}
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

function CreateGroupModal({
  open,
  onClose,
  onCreated,
}: {
  open: boolean
  onClose: () => void
  onCreated: (group: Group) => void
}) {
  const [form] = Form.useForm<CreateGroupBody>()
  const { message } = App.useApp()
  const create = useCollabMutation(api.createGroup, {
    successMessage: '协作组已创建',
    onSuccess: (group) => {
      form.resetFields()
      onCreated(group)
    },
  })

  return (
    <Modal
      open={open}
      title="新建协作组"
      okText="创建"
      confirmLoading={create.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Form
        form={form}
        layout="vertical"
        onFinish={(values) => {
          if (!values.name?.trim()) {
            message.warning('请填写组名')
            return
          }
          create.mutate({ name: values.name.trim(), description: values.description?.trim() || null })
        }}
      >
        <Form.Item
          name="name"
          label="组名"
          rules={[{ required: true, message: '请填写组名' }]}
        >
          <Input maxLength={64} placeholder="例如：设计组 / 项目 A" />
        </Form.Item>
        <Form.Item name="description" label="描述">
          <Input.TextArea rows={3} maxLength={500} showCount placeholder="可选" />
        </Form.Item>
      </Form>
    </Modal>
  )
}
