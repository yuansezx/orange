import { useEffect } from 'react'
import { Alert, App, Form, Input, Modal, Select } from 'antd'

import * as api from '../api'
import { GRANTABLE_ROLE_OPTIONS } from '../constants'
import { useCollabMutation } from '../hooks'
import type { GrantableRole, Group } from '../types'
import { GroupSelect } from './GroupSelect'

interface Props {
  group: Group
  groups: Group[]
  open: boolean
  onClose: () => void
  onCreated?: () => void
}

/** 申请加入其他组：本组 = 申请方（source），对方 = 目标组（target）。 */
export function ApplyToJoinModal({ group, groups, open, onClose, onCreated }: Props) {
  const { message } = App.useApp()
  const [form] = Form.useForm<{
    target_group_id: string
    proposed_role: GrantableRole
    description?: string
  }>()
  const create = useCollabMutation(api.createRequest, {
    onSuccess: (data) => {
      message.success(
        data.status === 'accepted'
          ? '已自动通过，参与关系已建立'
          : '已发起申请，等待对方审批',
      )
      onClose()
      onCreated?.()
    },
  })

  useEffect(() => {
    if (open) form.setFieldsValue({ proposed_role: 'member' })
  }, [form, open])

  return (
    <Modal
      open={open}
      title="申请加入其他组"
      okText="发起申请"
      confirmLoading={create.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 12 }}
        message={`以「${group.name}」的身份申请加入另一个组；对方组的管理员同意后才会建立关系。若你同时具备对方组的管理权限，将自动通过。`}
      />
      <Form
        form={form}
        layout="vertical"
        onFinish={(values) => {
          if (values.target_group_id === group.id) {
            message.warning('不能申请加入本组')
            return
          }
          create.mutate({
            source_group_id: group.id,
            target_group_id: values.target_group_id,
            direction: 'apply',
            proposed_role: values.proposed_role,
            description: values.description?.trim() || null,
          })
        }}
      >
        <Form.Item label="申请方">
          <Input value={group.name} disabled />
        </Form.Item>
        <Form.Item
          name="target_group_id"
          label="想加入的组"
          rules={[{ required: true, message: '请选择或输入目标组' }]}
        >
          <GroupSelect groups={groups} excludeId={group.id}
                       placeholder="选择要加入的协作组" />
        </Form.Item>
        <Form.Item name="proposed_role" label="希望的角色" rules={[{ required: true }]}>
          <Select options={GRANTABLE_ROLE_OPTIONS} />
        </Form.Item>
        <Form.Item name="description" label="说明">
          <Input.TextArea rows={3} maxLength={500} showCount
                          placeholder="可选，向对方说明加入用途" />
        </Form.Item>
      </Form>
    </Modal>
  )
}

/** 邀请其他组加入：本组 = 目标组（target），对方 = 被邀请组（source）。 */
export function InviteToJoinModal({ group, groups, open, onClose, onCreated }: Props) {
  const { message } = App.useApp()
  const [form] = Form.useForm<{
    source_group_id: string
    proposed_role: GrantableRole
    description?: string
  }>()
  const create = useCollabMutation(api.createRequest, {
    onSuccess: (data) => {
      message.success(
        data.status === 'accepted'
          ? '对方组已自动接受，参与关系已建立'
          : '已发出邀请，等待对方审批',
      )
      onClose()
      onCreated?.()
    },
  })

  useEffect(() => {
    if (open) form.setFieldsValue({ proposed_role: 'member' })
  }, [form, open])

  return (
    <Modal
      open={open}
      title="邀请其他组加入"
      okText="发出邀请"
      confirmLoading={create.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 12 }}
        message={`邀请另一个组加入「${group.name}」；对方组的管理员同意后才会建立关系。若你同时具备对方组的管理权限，将自动通过。`}
      />
      <Form
        form={form}
        layout="vertical"
        onFinish={(values) => {
          if (values.source_group_id === group.id) {
            message.warning('不能邀请本组')
            return
          }
          create.mutate({
            source_group_id: values.source_group_id,
            target_group_id: group.id,
            direction: 'invite',
            proposed_role: values.proposed_role,
            description: values.description?.trim() || null,
          })
        }}
      >
        <Form.Item label="本组">
          <Input value={group.name} disabled />
        </Form.Item>
        <Form.Item
          name="source_group_id"
          label="想邀请的组"
          rules={[{ required: true, message: '请选择或输入要邀请的组' }]}
        >
          <GroupSelect groups={groups} excludeId={group.id}
                       placeholder="选择要邀请的协作组" />
        </Form.Item>
        <Form.Item name="proposed_role" label="授予角色" rules={[{ required: true }]}>
          <Select options={GRANTABLE_ROLE_OPTIONS} />
        </Form.Item>
        <Form.Item name="description" label="说明">
          <Input.TextArea rows={3} maxLength={500} showCount
                          placeholder="可选，向对方说明邀请用途" />
        </Form.Item>
      </Form>
    </Modal>
  )
}
