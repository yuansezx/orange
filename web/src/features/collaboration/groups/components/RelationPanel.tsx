import { useState } from 'react'
import {
  Alert,
  App,
  Button,
  Empty,
  List,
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
import { ApplyToJoinModal, InviteToJoinModal } from './JoinRequestModals'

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
  const [applyOpen, setApplyOpen] = useState(false)
  const [inviteOpen, setInviteOpen] = useState(false)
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
    title: '移除这条参与关系？',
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
                  onClick={() => setApplyOpen(true)}>
            申请加入其他组
          </Button>
        )}
        {canManage && side === 'incoming' && (
          <Button size="small" icon={<IconPlus size={16} />}
                  onClick={() => setInviteOpen(true)}>
            邀请其他组加入
          </Button>
        )}
      </Space>

      <Typography.Text type="secondary">
        申请加入 / 邀请加入后，需要对方组管理员审批；调整已建立关系的角色需要双方管理员都有权限；移除关系可由任一方管理员操作。
      </Typography.Text>

      {error ? (
        <Alert type="error" showIcon message={error.message} />
      ) : data.length === 0 ? (
        <Empty description={side === 'outgoing' ? '本组还没有加入其他组' : '还没有组加入本组'} />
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
                  ? '本组成员按该角色在加入的组生效'
                  : '来源组成员按该角色在本组生效'}
              />
            </List.Item>
          )}
        />
      )}

      <ApplyToJoinModal
        group={group}
        groups={groups}
        open={applyOpen}
        onClose={() => setApplyOpen(false)}
      />
      <InviteToJoinModal
        group={group}
        groups={groups}
        open={inviteOpen}
        onClose={() => setInviteOpen(false)}
      />
    </Space>
  )
}
