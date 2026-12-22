import { useEffect } from 'react'
import { Form, Input, Modal } from 'antd'

import * as api from '../api'
import { useCollabMutation } from '../hooks'
import type { GroupPreview } from '../types'

interface Props {
  group: GroupPreview | null
  onClose: () => void
}

/** 申请加入协作组（需审批的组）：填写可选申请说明。 */
export function JoinGroupModal({ group, onClose }: Props) {
  const [form] = Form.useForm<{ message: string | null }>()
  const join = useCollabMutation(
    (vars: { groupId: string; message: string | null }) =>
      api.joinGroup(vars.groupId, { message: vars.message }),
    {
      successMessage: '已提交申请，等待管理员审批',
      onSuccess: onClose,
    },
  )

  useEffect(() => {
    if (group) form.resetFields()
  }, [form, group])

  return (
    <Modal
      open={group !== null}
      title={`申请加入「${group?.name ?? ''}」`}
      okText="提交申请"
      confirmLoading={join.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Form
        form={form}
        layout="vertical"
        onFinish={(values) => group && join.mutate({
          groupId: group.id,
          message: values.message?.trim() || null,
        })}
      >
        <Form.Item name="message" label="申请说明">
          <Input.TextArea rows={3} maxLength={500} showCount
                          placeholder="可选，向管理员说明加入用途" />
        </Form.Item>
      </Form>
    </Modal>
  )
}
