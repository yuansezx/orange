import { useEffect, useState } from 'react'
import dayjs from 'dayjs'
import {
  Alert,
  App,
  Button,
  Card,
  Descriptions,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Tag,
  Tabs,
  Typography,
} from 'antd'

import { usePermission } from '@features/auth'
import {
  IconArchive,
  IconEdit,
  IconLogout,
  IconRestore,
  IconTrashX,
  IconWorld,
  SourceTag,
  UserAvatar,
} from '@shared/ui'

import * as api from '../api'
import {
  GROUP_ROLE_COLOR,
  GROUP_ROLE_LABEL,
  GROUP_STATUS_COLOR,
  GROUP_STATUS_LABEL,
  JOIN_MODE_COLOR,
  JOIN_MODE_LABEL,
} from '../constants'
import { useCollabMutation, useGroupResourceSummary, useMembers } from '../hooks'
import type { Group, GroupMember, TransferOwnerBody } from '../types'
import { AccessPolicyModal } from './AccessPolicyModal'
import { GroupJoinRequestPanel } from './GroupJoinRequestPanel'
import { GroupSelect } from './GroupSelect'
import { MemberPanel } from './MemberPanel'
import { RelationPanel } from './RelationPanel'
import { RequestPanel } from './RequestPanel'
import { ResourcePanel } from './ResourcePanel'

interface Props {
  group: Group
  groups: Group[]
  tab: string
  onTabChange: (tab: string) => void
  onDissolved: () => void
}

export function GroupDetailPanel({ group, groups, tab, onTabChange, onDissolved }: Props) {
  const { modal } = App.useApp()
  const { me } = usePermission()
  const isSuperAdmin = me?.user_type === 'super_admin'
  const isOwner = group.my_role === 'owner' || isSuperAdmin
  const canManage = isOwner || group.my_role === 'manager'
  const { data: memberData } = useMembers(group.id)

  const archive = useCollabMutation(() => api.archiveGroup(group.id), {
    successMessage: '已归档',
  })
  const unarchive = useCollabMutation(() => api.unarchiveGroup(group.id), {
    successMessage: '已取消归档',
  })
  const leave = useCollabMutation(() => api.leaveGroup(group.id), {
    successMessage: '已退出协作组',
    onSuccess: onDissolved,
  })

  const confirmArchive = () => modal.confirm({
    title: `归档协作组「${group.name}」？`,
    content: '归档后组内内容会冻结：不能新建、修改或删除内容，但成员、关系和组信息仍可管理。',
    onOk: () => archive.mutateAsync(),
  })

  const confirmLeave = () => modal.confirm({
    title: `退出协作组「${group.name}」？`,
    content: '退出后需要重新被添加才能回到该组。',
    okButtonProps: { danger: true },
    onOk: () => leave.mutateAsync(),
  })

  return (
    <Card
      title={(
        <Space size={8} wrap>
          <span>{group.name}</span>
          <Tag color={GROUP_STATUS_COLOR[group.status]}>
            {GROUP_STATUS_LABEL[group.status]}
          </Tag>
          {group.my_role && (
            <Tag color={GROUP_ROLE_COLOR[group.my_role]}>
              {GROUP_ROLE_LABEL[group.my_role]}
            </Tag>
          )}
        </Space>
      )}
      extra={(
        <Space wrap>
          {canManage && (
            <EditGroupButton group={group} />
          )}
          {isOwner && (
            <AccessPolicyButton group={group} />
          )}
          {group.status === 'active' && isOwner && (
            <Button size="small" icon={<IconArchive size={16} />}
                    loading={archive.isPending} onClick={confirmArchive}>
              归档
            </Button>
          )}
          {group.status === 'archived' && canManage && (
            <Button size="small" icon={<IconRestore size={16} />}
                    loading={unarchive.isPending}
                    onClick={() => unarchive.mutate()}>
              取消归档
            </Button>
          )}
          {isOwner && (
            <TransferOwnerButton group={group} groups={groups}
                                 members={memberData?.members ?? []} />
          )}
          {isOwner && (
            <DissolveButton group={group} onDissolved={onDissolved} />
          )}
          {!isOwner && group.my_role && (
            <Button size="small" danger icon={<IconLogout size={16} />}
                    loading={leave.isPending} onClick={confirmLeave}>
              退出
            </Button>
          )}
        </Space>
      )}
    >
      {group.status === 'archived' && (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
          message="该协作组已归档：内容冻结，成员 / 关系 / 组信息仍可管理。"
        />
      )}

      <Tabs
        activeKey={tab}
        onChange={onTabChange}
        items={[
          {
            key: 'overview',
            label: '概览',
            children: <GroupOverview group={group} />,
          },
          ...(canManage ? [{
            key: 'resources',
            label: '资源',
            children: <ResourcePanel group={group} />,
          }] : []),
          {
            key: 'members',
            label: '成员',
            children: <MemberPanel group={group} />,
          },
          {
            key: 'relations',
            label: '参与关系',
            children: <RelationPanel group={group} groups={groups} />,
          },
          {
            key: 'requests',
            label: '参与请求',
            children: <RequestPanel group={group} groups={groups} />,
          },
          ...(canManage ? [{
            key: 'join-requests',
            label: '入组申请',
            children: <GroupJoinRequestPanel group={group} />,
          }] : []),
        ]}
      />
    </Card>
  )
}

function GroupOverview({ group }: { group: Group }) {
  const ownerName = group.owner.name ?? group.owner.id

  return (
    <Descriptions
      column={{ xs: 1, sm: 1, md: 2 }}
      items={[
        { key: 'name', label: '组名', children: group.name },
        {
          key: 'id',
          label: '组 ID',
          children: <Typography.Text copyable>{group.id}</Typography.Text>,
        },
        {
          key: 'owner',
          label: '群主',
          children: group.owner.kind === 'group' ? (
            <SourceTag kind="group">{ownerName}</SourceTag>
          ) : (
            <Space size={6}>
              <UserAvatar name={ownerName} src={group.owner.avatar_url} size={20} />
              {ownerName}
            </Space>
          ),
        },
        {
          key: 'role',
          label: '我的角色',
          children: group.my_role
            ? <Tag color={GROUP_ROLE_COLOR[group.my_role]}>
                {GROUP_ROLE_LABEL[group.my_role]}
              </Tag>
            : '—',
        },
        {
          key: 'status',
          label: '状态',
          children: <Tag color={GROUP_STATUS_COLOR[group.status]}>
            {GROUP_STATUS_LABEL[group.status]}
          </Tag>,
        },
        {
          key: 'searchable',
          label: '可被发现',
          children: group.searchable ? '是' : '否',
        },
        {
          key: 'join_mode',
          label: '加入方式',
          children: <Tag color={JOIN_MODE_COLOR[group.join_mode]}>
            {JOIN_MODE_LABEL[group.join_mode]}
          </Tag>,
        },
        { key: 'description', label: '描述', children: group.description || '—', span: 2 },
        {
          key: 'created_at',
          label: '创建时间',
          children: dayjs(group.created_at).format('YYYY-MM-DD HH:mm'),
        },
        {
          key: 'updated_at',
          label: '更新时间',
          children: group.updated_at
            ? dayjs(group.updated_at).format('YYYY-MM-DD HH:mm')
            : '—',
        },
      ]}
    />
  )
}

function EditGroupButton({ group }: { group: Group }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button size="small" icon={<IconEdit size={16} />} onClick={() => setOpen(true)}>
        编辑
      </Button>
      <EditGroupModal group={group} open={open} onClose={() => setOpen(false)} />
    </>
  )
}

function AccessPolicyButton({ group }: { group: Group }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button size="small" icon={<IconWorld size={16} />} onClick={() => setOpen(true)}>
        发现与加入
      </Button>
      <AccessPolicyModal group={group} open={open} onClose={() => setOpen(false)} />
    </>
  )
}

function EditGroupModal({
  group,
  open,
  onClose,
}: {
  group: Group
  open: boolean
  onClose: () => void
}) {
  const [form] = Form.useForm<{ name: string; description: string | null }>()
  const update = useCollabMutation(
    (values: { name: string; description: string | null }) =>
      api.updateGroup(group.id, values),
    {
      successMessage: '已更新',
      onSuccess: onClose,
    },
  )

  useEffect(() => {
    if (open) {
      form.setFieldsValue({ name: group.name, description: group.description })
    }
  }, [form, group, open])

  return (
    <Modal
      open={open}
      title="编辑协作组"
      okText="保存"
      confirmLoading={update.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Form form={form} layout="vertical" onFinish={(values) => update.mutate({
        name: values.name.trim(),
        description: values.description?.trim() || null,
      })}>
        <Form.Item name="name" label="组名" rules={[{ required: true }]}>
          <Input maxLength={64} />
        </Form.Item>
        <Form.Item name="description" label="描述">
          <Input.TextArea rows={3} maxLength={500} showCount />
        </Form.Item>
      </Form>
    </Modal>
  )
}

function TransferOwnerButton({
  group,
  groups,
  members,
}: {
  group: Group
  groups: Group[]
  members: GroupMember[]
}) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button size="small" onClick={() => setOpen(true)}>转让群主</Button>
      <TransferOwnerModal
        group={group}
        groups={groups}
        members={members}
        open={open}
        onClose={() => setOpen(false)}
      />
    </>
  )
}

function TransferOwnerModal({
  group,
  groups,
  members,
  open,
  onClose,
}: {
  group: Group
  groups: Group[]
  members: GroupMember[]
  open: boolean
  onClose: () => void
}) {
  const [form] = Form.useForm<TransferOwnerBody>()
  const kind = Form.useWatch('owner_kind', form)
  const transfer = useCollabMutation(
    (values: TransferOwnerBody) => api.transferOwner(group.id, values),
    { successMessage: '群主已转让', onSuccess: onClose },
  )

  useEffect(() => {
    if (open) form.setFieldsValue({ owner_kind: 'user', owner_id: undefined })
  }, [form, open])

  const memberOptions = members.map((member) => ({
    value: member.user_id,
    label: member.user
      ? `${member.user.nickname || member.user.username}（${member.user.username}）`
      : member.user_id,
  }))

  return (
    <Modal
      open={open}
      title="转让群主"
      okText="转让"
      confirmLoading={transfer.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 12 }}
        message="转让给用户时，目标必须是组内成员；不能转让给当前组自己或形成循环归属。"
      />
      <Form
        form={form}
        layout="vertical"
        onValuesChange={(changed) => {
          if ('owner_kind' in changed) form.setFieldValue('owner_id', undefined)
        }}
        onFinish={(values) => transfer.mutate(values)}
      >
        <Form.Item name="owner_kind" label="新群主类型" rules={[{ required: true }]}>
          <Select options={[
            { value: 'user', label: '用户' },
            { value: 'group', label: '协作组' },
          ]} />
        </Form.Item>
        <Form.Item name="owner_id" label={kind === 'group' ? '目标组' : '目标成员'}
                   rules={[{ required: true, message: '请选择目标' }]}>
          {kind === 'group'
            ? <GroupSelect groups={groups} excludeId={group.id} />
            : <Select options={memberOptions} showSearch optionFilterProp="label"
                      placeholder="选择组内成员" />}
        </Form.Item>
      </Form>
    </Modal>
  )
}

function DissolveButton({
  group,
  onDissolved,
}: {
  group: Group
  onDissolved: () => void
}) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button size="small" danger icon={<IconTrashX size={16} />}
              onClick={() => setOpen(true)}>
        解散
      </Button>
      <DissolveModal group={group} open={open} onClose={() => setOpen(false)}
                     onDissolved={onDissolved} />
    </>
  )
}

function DissolveModal({
  group,
  open,
  onClose,
  onDissolved,
}: {
  group: Group
  open: boolean
  onClose: () => void
  onDissolved: () => void
}) {
  const [form] = Form.useForm<{ name: string }>()
  const value = Form.useWatch('name', form)
  // 有存活资源时用「输入组名」摩擦；无资源一次确认即可。未知（加载中）按有资源处理。
  const { data: resourceSummary } = useGroupResourceSummary(group.id)
  const resourceTotal = resourceSummary?.total
  const hasResources = (resourceTotal ?? 0) > 0
  const needsTyping = resourceTotal === undefined || hasResources
  const alertMessage = resourceTotal === undefined
    ? '解散后协作组及其成员、参与关系和待处理请求都会移除；请输入组名确认。'
    : hasResources
      ? `该组还有 ${resourceTotal} 个资源，解散后将一并软删；请输入组名确认。`
      : '解散后协作组及其成员、参与关系和待处理请求都会移除。'

  const dissolve = useCollabMutation(() => api.dissolveGroup(group.id), {
    successMessage: '协作组已解散',
    onSuccess: () => {
      onClose()
      onDissolved()
    },
  })

  useEffect(() => {
    if (open) form.resetFields()
  }, [form, open])

  return (
    <Modal
      open={open}
      title={`解散协作组「${group.name}」`}
      okText="解散"
      okButtonProps={{ danger: true, disabled: needsTyping && value !== group.name }}
      confirmLoading={dissolve.isPending}
      onOk={() => dissolve.mutate()}
      onCancel={onClose}
      destroyOnClose
    >
      <Alert type="error" showIcon style={{ marginBottom: 12 }} message={alertMessage} />
      <Form form={form} layout="vertical">
        {needsTyping && (
          <Form.Item name="name" label={`输入组名「${group.name}」确认`}
                     rules={[{ required: true }]}>
            <Input />
          </Form.Item>
        )}
      </Form>
    </Modal>
  )
}
