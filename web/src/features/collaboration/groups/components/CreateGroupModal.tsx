import { App, Form, Input, Modal } from 'antd'

import * as api from '../api'
import { useCollabMutation } from '../hooks'
import type { CreateGroupBody, Group } from '../types'

interface Props {
  open: boolean
  onClose: () => void
  onCreated: (group: Group) => void
}

/** 新建协作组（组列表页 / workspace 侧栏共用）。 */
export function CreateGroupModal({ open, onClose, onCreated }: Props) {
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
          create.mutate({
            name: values.name.trim(),
            description: values.description?.trim() || null,
          })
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
