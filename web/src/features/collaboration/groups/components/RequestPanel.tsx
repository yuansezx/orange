import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import dayjs from 'dayjs'
import {
  Alert,
  App,
  Button,
  Empty,
  Form,
  Input,
  List,
  Modal,
  Segmented,
  Select,
  Space,
  Tag,
  Typography,
} from 'antd'

import { usePermission } from '@features/auth'
import { IconArrowRight, IconPlus, userChoiceLabel } from '@shared/ui'

import * as api from '../api'
import {
  GRANTABLE_ROLE_OPTIONS,
  GROUP_ROLE_COLOR,
  GROUP_ROLE_LABEL,
  REQUEST_DIRECTION_LABEL,
  REQUEST_DIRECTION_OPTIONS,
  REQUEST_STATUS_COLOR,
  REQUEST_STATUS_LABEL,
  REQUEST_VIEW_LABEL,
} from '../constants'
import { useCollabMutation, useRequests } from '../hooks'
import type {
  CreateRequestBody,
  GrantableRole,
  Group,
  GroupRelationRequest,
  RequestView,
} from '../types'
import { GroupSelect } from './GroupSelect'

interface Props {
  group: Group
  groups: Group[]
}

type ActionState =
  | { type: 'return'; request: GroupRelationRequest }
  | { type: 'accept'; request: GroupRelationRequest }
  | { type: 'material'; request: GroupRelationRequest }
  | null

export function RequestPanel({ group, groups }: Props) {
  const { modal } = App.useApp()
  const { me } = usePermission()
  const isSuperAdmin = me?.user_type === 'super_admin'
  const canManage = isSuperAdmin
    || group.my_role === 'owner'
    || group.my_role === 'manager'

  const [view, setView] = useState<RequestView>('inbox')
  const [createOpen, setCreateOpen] = useState(false)
  const [action, setAction] = useState<ActionState>(null)
  const { data = [], isLoading, error } = useRequests(group.id, view)

  const reject = useCollabMutation(
    (requestId: string) => api.rejectRequest(requestId),
    { successMessage: '已拒绝' },
  )
  const cancel = useCollabMutation(
    (requestId: string) => api.cancelRequest(requestId),
    { successMessage: '已撤销' },
  )
  const resubmit = useCollabMutation(
    (requestId: string) => api.resubmitRequest(requestId),
    { successMessage: '已重新提交' },
  )
  const remove = useCollabMutation(
    (requestId: string) => api.deleteRequest(requestId),
    { successMessage: '已删除' },
  )

  const confirmReject = (request: GroupRelationRequest) => modal.confirm({
    title: '拒绝该参与请求？',
    content: '拒绝后请求进入终态，发起侧需要重新发起。',
    okButtonProps: { danger: true },
    onOk: () => reject.mutateAsync(request.id),
  })

  const confirmCancel = (request: GroupRelationRequest) => modal.confirm({
    title: '撤销该参与请求？',
    content: '撤销后可在「我发起的」里删除清理。',
    okButtonProps: { danger: true },
    onOk: () => cancel.mutateAsync(request.id),
  })

  const confirmDelete = (request: GroupRelationRequest) => modal.confirm({
    title: '删除该已撤销请求？',
    content: '软删后该请求从列表移除。',
    okButtonProps: { danger: true },
    onOk: () => remove.mutateAsync(request.id),
  })

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Space wrap>
        <Segmented
          value={view}
          options={(Object.keys(REQUEST_VIEW_LABEL) as RequestView[]).map((key) => ({
            value: key,
            label: REQUEST_VIEW_LABEL[key],
          }))}
          onChange={(value) => setView(value as RequestView)}
        />
        {canManage && (
          <Button size="small" icon={<IconPlus size={16} />}
                  onClick={() => setCreateOpen(true)}>
            发起请求
          </Button>
        )}
      </Space>

      <Typography.Text type="secondary">
        同组对允许多个活跃请求；一个通过后，其余自动失效。成员不参与发起 / 审批。
      </Typography.Text>

      {error ? (
        <Alert type="error" showIcon message={error.message} />
      ) : data.length === 0 ? (
        <Empty description="没有参与请求" />
      ) : (
        <List
          loading={isLoading}
          dataSource={data}
          renderItem={(request) => (
            <List.Item
              actions={renderActions(request)}
            >
              <List.Item.Meta
                title={(
                  <Space size={6} wrap>
                    <Tag>{REQUEST_DIRECTION_LABEL[request.direction]}</Tag>
                    <Tag color={REQUEST_STATUS_COLOR[request.status]}>
                      {REQUEST_STATUS_LABEL[request.status]}
                    </Tag>
                    <span>{request.source?.name ?? request.source_group_id}</span>
                    <IconArrowRight size={14} />
                    <span>{request.target?.name ?? request.target_group_id}</span>
                    <Tag color={GROUP_ROLE_COLOR[request.proposed_role]}>
                      拟授 {GROUP_ROLE_LABEL[request.proposed_role]}
                    </Tag>
                  </Space>
                )}
                description={(
                  <Space direction="vertical" size={2}>
                    <Typography.Text type="secondary">
                      发起人：{request.requester
                        ? userChoiceLabel(request.requester.username, request.requester.nickname)
                        : request.requested_by}
                      {' · '}
                      {dayjs(request.created_at).format('YYYY-MM-DD HH:mm')}
                    </Typography.Text>
                    {request.description && (
                      <Typography.Text>{request.description}</Typography.Text>
                    )}
                    {request.return_reason && (
                      <Typography.Text type="warning">
                        退回原因：{request.return_reason}
                      </Typography.Text>
                    )}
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
      )}

      <CreateRequestModal
        group={group}
        groups={groups}
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={() => setView('outbox')}
      />

      <ReturnModal
        request={action?.type === 'return' ? action.request : null}
        onClose={() => setAction(null)}
      />
      <AcceptModal
        request={action?.type === 'accept' ? action.request : null}
        onClose={() => setAction(null)}
      />
      <MaterialModal
        request={action?.type === 'material' ? action.request : null}
        onClose={() => setAction(null)}
      />
    </Space>
  )

  function renderActions(request: GroupRelationRequest) {
    const isInitiator = request.initiator_group_id === group.id
    const isApprover = request.approver_group_id === group.id
    const actions: ReactNode[] = []

    if (isApprover && request.status === 'pending') {
      actions.push(
        <Button key="return" size="small"
                onClick={() => setAction({ type: 'return', request })}>
          退回
        </Button>,
        <Button key="accept" size="small" type="primary"
                onClick={() => setAction({ type: 'accept', request })}>
          通过
        </Button>,
        <Button key="reject" size="small" danger
                onClick={() => confirmReject(request)}>
          拒绝
        </Button>,
      )
    }

    if (isInitiator && (request.status === 'pending' || request.status === 'returned')) {
      actions.push(
        <Button key="material" size="small"
                onClick={() => setAction({ type: 'material', request })}>
          修改
        </Button>,
        <Button key="cancel" size="small" danger
                onClick={() => confirmCancel(request)}>
          撤回
        </Button>,
      )
    }

    if (isInitiator && request.status === 'returned') {
      actions.push(
        <Button key="resubmit" size="small" type="primary"
                loading={resubmit.isPending && resubmit.variables === request.id}
                onClick={() => resubmit.mutate(request.id)}>
          重提
        </Button>,
      )
    }

    if (isInitiator && request.status === 'cancelled') {
      actions.push(
        <Button key="delete" size="small" danger
                onClick={() => confirmDelete(request)}>
          删除
        </Button>,
      )
    }

    return actions
  }
}

function CreateRequestModal({
  group,
  groups,
  open,
  onClose,
  onCreated,
}: {
  group: Group
  groups: Group[]
  open: boolean
  onClose: () => void
  onCreated: () => void
}) {
  const { message } = App.useApp()
  const [form] = Form.useForm<CreateRequestBody>()
  const create = useCollabMutation(api.createRequest, {
    successMessage: '参与请求已发起',
    onSuccess: () => {
      onClose()
      onCreated()
    },
  })

  useEffect(() => {
    if (open) {
      const target = groups.find((item) => item.id !== group.id)
      form.setFieldsValue({
        source_group_id: group.id,
        target_group_id: target?.id,
        direction: 'apply',
        proposed_role: 'member',
      })
    }
  }, [form, group.id, groups, open])

  return (
    <Modal
      open={open}
      title="发起参与请求"
      okText="发起"
      confirmLoading={create.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Form
        form={form}
        layout="vertical"
        onFinish={(values) => {
          if (values.source_group_id === values.target_group_id) {
            message.warning('source 与 target 不能相同')
            return
          }
          create.mutate(values)
        }}
      >
        <Form.Item name="source_group_id" label="source 组" rules={[{ required: true }]}>
          <GroupSelect groups={groups} />
        </Form.Item>
        <Form.Item name="target_group_id" label="target 组" rules={[{ required: true }]}>
          <GroupSelect groups={groups} />
        </Form.Item>
        <Form.Item name="direction" label="方向" rules={[{ required: true }]}>
          <Select options={REQUEST_DIRECTION_OPTIONS} />
        </Form.Item>
        <Form.Item name="proposed_role" label="拟授角色" rules={[{ required: true }]}>
          <Select options={GRANTABLE_ROLE_OPTIONS} />
        </Form.Item>
        <Form.Item name="description" label="说明">
          <Input.TextArea rows={3} maxLength={500} showCount />
        </Form.Item>
      </Form>
    </Modal>
  )
}

function ReturnModal({
  request,
  onClose,
}: {
  request: GroupRelationRequest | null
  onClose: () => void
}) {
  const [form] = Form.useForm<{ reason: string }>()
  const submit = useCollabMutation(
    ({ id, reason }: { id: string; reason: string }) => api.returnRequest(id, reason),
    { successMessage: '已退回修改', onSuccess: onClose },
  )

  useEffect(() => {
    if (request) form.resetFields()
  }, [form, request])

  return (
    <Modal
      open={request !== null}
      title="退回修改"
      okText="退回"
      confirmLoading={submit.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Form
        form={form}
        layout="vertical"
        onFinish={(values) => request && submit.mutate({
          id: request.id,
          reason: values.reason.trim(),
        })}
      >
        <Form.Item name="reason" label="退回原因" rules={[{ required: true }]}>
          <Input.TextArea rows={3} maxLength={500} showCount />
        </Form.Item>
      </Form>
    </Modal>
  )
}

function AcceptModal({
  request,
  onClose,
}: {
  request: GroupRelationRequest | null
  onClose: () => void
}) {
  const [form] = Form.useForm<{ granted_role: GrantableRole }>()
  const submit = useCollabMutation(
    ({ id, role }: { id: string; role: GrantableRole }) => api.acceptRequest(id, role),
    { successMessage: '已通过', onSuccess: onClose },
  )

  useEffect(() => {
    if (request) form.setFieldsValue({ granted_role: request.proposed_role })
  }, [form, request])

  return (
    <Modal
      open={request !== null}
      title="通过参与请求"
      okText="通过"
      confirmLoading={submit.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 12 }}
        message="通过后会在同一事务内写入参与关系；同组对其他活跃请求将自动失效。"
      />
      <Form
        form={form}
        layout="vertical"
        onFinish={(values) => request && submit.mutate({
          id: request.id,
          role: values.granted_role,
        })}
      >
        <Form.Item name="granted_role" label="最终授予角色" rules={[{ required: true }]}>
          <Select options={GRANTABLE_ROLE_OPTIONS} />
        </Form.Item>
      </Form>
    </Modal>
  )
}

function MaterialModal({
  request,
  onClose,
}: {
  request: GroupRelationRequest | null
  onClose: () => void
}) {
  const [form] = Form.useForm<{ description: string | null; proposed_role: GrantableRole }>()
  const submit = useCollabMutation(
    ({ id, description, role }: {
      id: string
      description: string | null
      role: GrantableRole
    }) => api.changeRequestMaterial(id, { description, proposed_role: role }),
    { successMessage: '材料已更新', onSuccess: onClose },
  )

  useEffect(() => {
    if (request) {
      form.setFieldsValue({
        description: request.description,
        proposed_role: request.proposed_role,
      })
    }
  }, [form, request])

  return (
    <Modal
      open={request !== null}
      title="修改请求材料"
      okText="保存"
      confirmLoading={submit.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Form
        form={form}
        layout="vertical"
        onFinish={(values) => request && submit.mutate({
          id: request.id,
          description: values.description?.trim() || null,
          role: values.proposed_role,
        })}
      >
        <Form.Item name="proposed_role" label="拟授角色" rules={[{ required: true }]}>
          <Select options={GRANTABLE_ROLE_OPTIONS} />
        </Form.Item>
        <Form.Item name="description" label="说明">
          <Input.TextArea rows={3} maxLength={500} showCount />
        </Form.Item>
      </Form>
    </Modal>
  )
}
