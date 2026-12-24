import { Form, Input, Modal, Select } from 'antd'
import { useEffect } from 'react'

import { STATUS_OPTIONS } from '../../constants'
import type { PermissionFormValues, ResourcePermission } from '../types'

const TITLES = { create: '新增权限', edit: '编辑权限' } as const

const SURFACE_OPTIONS = [
  { value: 'admin', label: '管理侧' },
  { value: 'user', label: '用户侧' },
]

interface Props {
  open: boolean
  mode: 'create' | 'edit'
  initial?: ResourcePermission
  pending: boolean
  onSubmit: (values: PermissionFormValues) => void
  onClose: () => void
}

/** 权限表单弹窗（资源聚合内实体）：`action` 是身份，创建后不可改。 */
export function PermissionFormDialog({ open, mode, initial, pending, onSubmit, onClose }: Props) {
  const [form] = Form.useForm<PermissionFormValues>()

  useEffect(() => {
    if (!open) return
    form.setFieldsValue(
      initial
        ? {
            action: initial.action,
            name: initial.name,
            description: initial.description ?? undefined,
            status: initial.status,
            surface: initial.surface ?? undefined,
          }
        : { action: '', name: '', description: '', status: 'active', surface: undefined },
    )
  }, [open, initial, form])

  return (
    <Modal
      open={open}
      title={TITLES[mode]}
      confirmLoading={pending}
      onOk={() => form.submit()}
      onCancel={onClose}
      okText="保存"
      cancelText="取消"
    >
      <Form form={form} layout="vertical" requiredMark={false} onFinish={onSubmit}>
        <Form.Item
          name="action"
          label="动作"
          rules={[{ required: true, message: '请输入动作' }]}
        >
          <Input maxLength={32} placeholder="如 export / reset-password" disabled={mode === 'edit'} />
        </Form.Item>
        <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
          <Input maxLength={64} placeholder="名称" />
        </Form.Item>
        <Form.Item name="description" label="描述">
          <Input.TextArea rows={3} maxLength={200} placeholder="描述" />
        </Form.Item>
        <Form.Item name="surface" label="侧">
          <Select allowClear placeholder="未标注" options={SURFACE_OPTIONS} />
        </Form.Item>
        <Form.Item name="status" label="状态" rules={[{ required: true }]}>
          <Select options={STATUS_OPTIONS} />
        </Form.Item>
      </Form>
    </Modal>
  )
}
