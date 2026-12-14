import { useMemo, useState } from 'react'
import {
  App,
  Button,
  Empty,
  Form,
  List,
  Modal,
  Select,
  Space,
  Tag,
  Typography,
} from 'antd'

import { usePermission } from '@features/auth'
import { IconPlus, IconUserX, SourceTag, UserAvatar } from '@shared/ui'

import * as api from '../api'
import { GROUP_ROLE_COLOR, GROUP_ROLE_LABEL, MEMBER_ROLE_OPTIONS } from '../constants'
import { useCollabMutation, useMembers } from '../hooks'
import type { Group, GroupMember, MemberRole } from '../types'
import { UserPicker } from './UserPicker'

interface Props {
  group: Group
}

export function MemberPanel({ group }: Props) {
  const { modal } = App.useApp()
  const { me } = usePermission()
  const isSuperAdmin = me?.user_type === 'super_admin'
  const isOwner = group.my_role === 'owner' || isSuperAdmin
  const canManage = isOwner || group.my_role === 'manager'

  const { data, isLoading, error } = useMembers(group.id)
  const members = data?.members ?? []
  const owner = data?.owner ?? group.owner
  const [addOpen, setAddOpen] = useState(false)

  const changeRole = useCollabMutation(
    ({ userId, role }: { userId: string; role: MemberRole }) =>
      api.changeMemberRole(group.id, userId, role),
    { successMessage: '成员角色已更新' },
  )
  const remove = useCollabMutation(
    (userId: string) => api.removeMember(group.id, userId),
    { successMessage: '成员已移除' },
  )

  const confirmRemove = (member: GroupMember) => modal.confirm({
    title: `移除成员「${memberDisplayName(member)}」？`,
    content: '移除后可以重新添加该成员。',
    okButtonProps: { danger: true },
    onOk: () => remove.mutateAsync(member.user_id),
  })

  if (error) {
    return <Typography.Text type="danger">{error.message}</Typography.Text>
  }

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Space wrap>
        <Tag color={GROUP_ROLE_COLOR.owner}>{GROUP_ROLE_LABEL.owner}</Tag>
        {owner.kind === 'group' ? (
          <SourceTag kind="group">{owner.name ?? owner.id}</SourceTag>
        ) : (
          <Space size={6}>
            <UserAvatar
              name={owner.name ?? owner.id}
              src={owner.avatar_url}
              size={20}
            />
            <Typography.Text>{owner.name ?? owner.id}</Typography.Text>
          </Space>
        )}
        {canManage && (
          <Button size="small" icon={<IconPlus size={16} />}
                  onClick={() => setAddOpen(true)}>
            添加成员
          </Button>
        )}
      </Space>

      {members.length === 0 ? (
        <Empty description="暂无成员" />
      ) : (
        <List
          loading={isLoading}
          dataSource={members}
          renderItem={(member) => {
            const canChangeRole = isOwner || (canManage && member.role !== 'manager')
            const roleOptions = isOwner
              ? MEMBER_ROLE_OPTIONS
              : MEMBER_ROLE_OPTIONS.filter((option) => option.value !== 'manager')
            return (
              <List.Item
                actions={[
                  canChangeRole ? (
                    <Select
                      key="role"
                      size="small"
                      value={member.role}
                      options={roleOptions}
                      style={{ width: 110 }}
                      onChange={(role: MemberRole) => changeRole.mutate({
                        userId: member.user_id,
                        role,
                      })}
                    />
                  ) : (
                    <Tag key="role" color={GROUP_ROLE_COLOR[member.role]}>
                      {GROUP_ROLE_LABEL[member.role]}
                    </Tag>
                  ),
                  ...(canManage && (member.role !== 'manager' || isOwner) ? [
                    <Button key="remove" size="small" danger type="text"
                            icon={<IconUserX size={16} />}
                            loading={remove.isPending && remove.variables === member.user_id}
                            onClick={() => confirmRemove(member)}>
                      移除
                    </Button>,
                  ] : []),
                ]}
              >
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 10,
                    flexWrap: 'wrap',
                    minWidth: 0,
                  }}
                >
                  <UserAvatar
                    name={memberDisplayName(member)}
                    src={member.user?.avatar_url}
                    size={32}
                  />
                  <Space size={6} wrap>
                    <span style={{ fontSize: 16, fontWeight: 600 }}>
                      {memberDisplayName(member)}
                    </span>
                    <Tag color={GROUP_ROLE_COLOR[member.role]}>
                      {GROUP_ROLE_LABEL[member.role]}
                    </Tag>
                  </Space>
                </div>
              </List.Item>
            )
          }}
        />
      )}

      <AddMemberModal
        group={group}
        isOwner={isOwner}
        open={addOpen}
        onClose={() => setAddOpen(false)}
      />
    </Space>
  )
}

function memberDisplayName(member: GroupMember): string {
  if (!member.user) return '用户已删除'
  return member.user.nickname || member.user.username
}

function AddMemberModal({
  group,
  isOwner,
  open,
  onClose,
}: {
  group: Group
  isOwner: boolean
  open: boolean
  onClose: () => void
}) {
  const [form] = Form.useForm<{ user_id: string; role: MemberRole }>()
  const add = useCollabMutation(
    (values: { user_id: string; role: MemberRole }) =>
      api.addMember(group.id, values),
    { successMessage: '成员已添加', onSuccess: onClose },
  )
  const roleOptions = useMemo(
    () => isOwner
      ? MEMBER_ROLE_OPTIONS
      : MEMBER_ROLE_OPTIONS.filter((option) => option.value !== 'manager'),
    [isOwner],
  )

  return (
    <Modal
      open={open}
      title="添加成员"
      okText="添加"
      confirmLoading={add.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Form
        form={form}
        layout="vertical"
        initialValues={{ role: 'member' }}
        onFinish={(values) => add.mutate(values)}
      >
        <Form.Item name="user_id" label="用户" rules={[{ required: true, message: '请选择用户' }]}>
          <UserPicker />
        </Form.Item>
        <Form.Item name="role" label="角色" rules={[{ required: true }]}>
          <Select options={roleOptions} />
        </Form.Item>
      </Form>
    </Modal>
  )
}
