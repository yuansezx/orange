import { useState } from 'react'
import {
  Alert,
  Button,
  Descriptions,
  Space,
  Spin,
  Tag,
  Typography,
} from 'antd'
import { useNavigate, useOutletContext } from 'react-router-dom'

import * as api from '../api'
import {
  GROUP_STATUS_COLOR,
  GROUP_STATUS_LABEL,
  JOIN_MODE_COLOR,
  JOIN_MODE_LABEL,
} from '../constants'
import {
  useCollabMutation,
  useGroupPreview,
  useMyJoinRequests,
} from '../hooks'
import type { CollabWorkspaceContext } from '../types'
import { JoinGroupModal } from './JoinGroupModal'
import { OwnerLabel } from './OwnerLabel'

interface Props {
  groupId: string
}

/** 组公开预览内容（发现页抽屉 / 链接直达页共用；含加入 / 申请 / 取消申请按钮）。 */
export function DiscoverGroupDetailContent({ groupId }: Props) {
  const navigate = useNavigate()
  const { basePath } = useOutletContext<CollabWorkspaceContext>()
  const { data: group, isLoading, error } = useGroupPreview(groupId)
  const { data: myPending = [] } = useMyJoinRequests('pending')
  const [applyOpen, setApplyOpen] = useState(false)

  const joinDirect = useCollabMutation(
    (id: string) => api.joinGroup(id),
    { successMessage: '已加入协作组' },
  )
  const cancel = useCollabMutation(
    (vars: { groupId: string; requestId: string }) =>
      api.cancelJoinRequest(vars.groupId, vars.requestId),
    { successMessage: '已取消申请' },
  )

  if (isLoading) return <Spin />
  if (error || !group) {
    return <Alert type="error" showIcon message="协作组不存在或未公开"
                  description={error?.message} />
  }

  const pending = myPending.find((item) => item.group_id === group.id)
  const canJoin = group.status === 'active' && group.join_mode !== 'disabled'

  const renderAction = () => {
    if (group.is_member) {
      return (
        <Button type="primary" onClick={() => navigate(`${basePath}/${group.id}`)}>
          打开协作组
        </Button>
      )
    }
    if (pending) {
      return (
        <Button danger loading={cancel.isPending}
                onClick={() => cancel.mutate({
                  groupId: group.id,
                  requestId: pending.id,
                })}>
          取消申请
        </Button>
      )
    }
    if (!canJoin) return null
    if (group.join_mode === 'direct') {
      return (
        <Button type="primary" loading={joinDirect.isPending}
                onClick={() => joinDirect.mutate(group.id)}>
          直接加入
        </Button>
      )
    }
    return (
      <Button type="primary" onClick={() => setApplyOpen(true)}>
        申请加入
      </Button>
    )
  }

  const action = renderAction()

  return (
    <Space direction="vertical" size={12} style={{ width: '100%' }}>
      {group.status !== 'active' && (
        <Alert
          type="warning"
          showIcon
          message="该协作组已归档，暂不接受加入。"
        />
      )}
      {group.join_mode === 'disabled' && !group.is_member && (
        <Alert
          type="info"
          showIcon
          message="该协作组暂不开放加入，可以联系群主或管理员直接添加。"
        />
      )}
      <Descriptions
        column={1}
        items={[
          {
            key: 'name',
            label: '组名',
            children: (
              <Space size={6} wrap>
                <span>{group.name}</span>
                <Tag color={JOIN_MODE_COLOR[group.join_mode]}>
                  {JOIN_MODE_LABEL[group.join_mode]}
                </Tag>
                <Tag color={GROUP_STATUS_COLOR[group.status]}>
                  {GROUP_STATUS_LABEL[group.status]}
                </Tag>
              </Space>
            ),
          },
          {
            key: 'id',
            label: '组 ID',
            children: <Typography.Text copyable>{group.id}</Typography.Text>,
          },
          {
            key: 'owner',
            label: '群主',
            children: <OwnerLabel owner={group.owner} size={20} />,
          },
          { key: 'members', label: '成员数', children: group.member_count },
          { key: 'description', label: '描述', children: group.description || '—' },
        ]}
      />
      {action && <Space>{action}</Space>}

      <JoinGroupModal
        group={applyOpen ? group : null}
        onClose={() => setApplyOpen(false)}
      />
    </Space>
  )
}
