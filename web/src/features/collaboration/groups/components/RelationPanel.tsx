import { useState } from 'react'
import {
  Alert,
  App,
  Button,
  Empty,
  Form,
  List,
  Modal,
  Segmented,
  Select,
  Space,
  Tag,
  Typography,
} from 'antd'

import { usePermission } from '@features/auth'
import { IconArrowRight, IconPlus, IconX } from '@shared/ui'

import * as api from '../api'
import {
  GRANTABLE_ROLE_OPTIONS,
  GROUP_ROLE_COLOR,
  GROUP_ROLE_LABEL,
  RELATION_SIDE_LABEL,
} from '../constants'
import { useCollabMutation, useRelations } from '../hooks'
import type { GrantableRole, Group, GroupRelation, RelationSide } from '../types'
import { GroupSelect } from './GroupSelect'

interface Props {
  group: Group
  groups: Group[]
}

export function RelationPanel({ group, groups }: Props) {
  const { modal } = App.useApp()
  const { me } = usePermission()
  const isSuperAdmin = me?.user_type === 'super_admin'
  const canManage = isSuperAdmin
    || group.my_role === 'owner'
    || group.my_role === 'manager'

  const [side, setSide] = useState<RelationSide>('outgoing')
  const [addOpen, setAddOpen] = useState(false)
  const { data = [], isLoading, error } = useRelations(group.id, side)

  const changeRole = useCollabMutation(
    ({ sourceId, targetId, role }: {
      sourceId: string
      targetId: string
      role: GrantableRole
    }) => api.changeRelationRole(sourceId, targetId, role),
    { successMessage: '参与关系角色已更新' },
  )
  const remove = useCollabMutation(
    ({ sourceId, targetId }: { sourceId: string; targetId: string }) =>
      api.removeRelation(sourceId, targetId),
    { successMessage: '参与关系已移除' },
  )

  const confirmRemove = (relation: GroupRelation) => modal.confirm({
    title: '移除参与关系？',
    content: `${relation.source?.name ?? relation.source_group_id} → ${relation.target?.name ?? relation.target_group_id}`,
    okButtonProps: { danger: true },
    onOk: () => remove.mutateAsync({
      sourceId: relation.source_group_id,
      targetId: relation.target_group_id,
    }),
  })

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Space wrap>
        <Segmented
          value={side}
          options={[
            { value: 'outgoing', label: RELATION_SIDE_LABEL.outgoing },
            { value: 'incoming', label: RELATION_SIDE_LABEL.incoming },
          ]}
          onChange={(value) => setSide(value as RelationSide)}
        />
        {canManage && side === 'outgoing' && (
          <Button size="small" icon={<IconPlus size={16} />}
                  onClick={() => setAddOpen(true)}>
            添加参与关系
          </Button>
        )}
      </Space>

      <Typography.Text type="secondary">
        直接添加 / 改角色需要同时具备两侧管理权限；移除可由任一侧管理发起。
      </Typography.Text>

      {error ? (
        <Alert type="error" showIcon message={error.message} />
      ) : data.length === 0 ? (
        <Empty description={side === 'outgoing' ? '本组还没有参与其他组' : '还没有组参与本组'} />
      ) : (
        <List
          loading={isLoading}
          dataSource={data}
          renderItem={(relation) => (
            <List.Item
              actions={[
                canManage ? (
                  <Select
                    key="role"
                    size="small"
                    value={relation.role}
                    options={GRANTABLE_ROLE_OPTIONS}
                    style={{ width: 110 }}
                    onChange={(role: GrantableRole) => changeRole.mutate({
                      sourceId: relation.source_group_id,
                      targetId: relation.target_group_id,
                      role,
                    })}
                  />
                ) : (
                  <Tag key="role" color={GROUP_ROLE_COLOR[relation.role]}>
                    {GROUP_ROLE_LABEL[relation.role]}
                  </Tag>
                ),
                ...(canManage ? [
                  <Button key="remove" size="small" danger type="text"
                          icon={<IconX size={16} />}
                          onClick={() => confirmRemove(relation)}>
                    移除
                  </Button>,
                ] : []),
              ]}
            >
              <List.Item.Meta
                title={(
                  <Space size={6} wrap>
                    <Tag color={GROUP_ROLE_COLOR[relation.role]}>
                      {GROUP_ROLE_LABEL[relation.role]}
                    </Tag>
                    <span>{relation.source?.name ?? relation.source_group_id}</span>
                    <IconArrowRight size={14} />
                    <span>{relation.target?.name ?? relation.target_group_id}</span>
                  </Space>
                )}
                description={side === 'outgoing'
                  ? '本组成员按该角色在目标组生效'
                  : '来源组成员按该角色在本组生效'}
              />
            </List.Item>
          )}
        />
      )}

      <AddRelationModal
        group={group}
        groups={groups}
        open={addOpen}
        onClose={() => setAddOpen(false)}
      />
    </Space>
  )
}

function AddRelationModal({
  group,
  groups,
  open,
  onClose,
}: {
  group: Group
  groups: Group[]
  open: boolean
  onClose: () => void
}) {
  const [form] = Form.useForm<{ target_group_id: string; role: GrantableRole }>()
  const add = useCollabMutation(
    (values: { target_group_id: string; role: GrantableRole }) =>
      api.addRelation(group.id, values),
    { successMessage: '参与关系已添加', onSuccess: onClose },
  )

  return (
    <Modal
      open={open}
      title="添加参与关系"
      okText="添加"
      confirmLoading={add.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 12 }}
        message="source 的成员会按 min(关系角色, 在 source 的直接角色) 在 target 生效；不传递。"
      />
      <Form
        form={form}
        layout="vertical"
        initialValues={{ role: 'member' }}
        onFinish={(values) => add.mutate(values)}
      >
        <Form.Item name="target_group_id" label="目标组" rules={[{ required: true }]}>
          <GroupSelect groups={groups} excludeId={group.id} />
        </Form.Item>
        <Form.Item name="role" label="角色" rules={[{ required: true }]}>
          <Select options={GRANTABLE_ROLE_OPTIONS} />
        </Form.Item>
      </Form>
    </Modal>
  )
}
