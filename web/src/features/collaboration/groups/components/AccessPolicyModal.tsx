import { useEffect } from 'react'
import { Form, Modal, Select, Switch, Typography } from 'antd'

import * as api from '../api'
import { JOIN_MODE_OPTIONS } from '../constants'
import { useCollabMutation } from '../hooks'
import type { Group, JoinMode } from '../types'

interface Props {
  group: Group
  open: boolean
  onClose: () => void
}

/** 发现与加入设置（owner-only，独立接口 + `group_manage_access` 能力）。 */
export function AccessPolicyModal({ group, open, onClose }: Props) {
  const [form] = Form.useForm<{ searchable: boolean; join_mode: JoinMode }>()
  const joinMode = Form.useWatch('join_mode', form)
  const save = useCollabMutation(
    (values: { searchable: boolean; join_mode: JoinMode }) =>
      api.updateAccessPolicy(group.id, values),
    { successMessage: '已更新发现与加入设置', onSuccess: onClose },
  )

  useEffect(() => {
    if (open) {
      form.setFieldsValue({
        searchable: group.searchable,
        join_mode: group.join_mode,
      })
    }
  }, [form, group, open])

  const hint = JOIN_MODE_OPTIONS.find((item) => item.value === joinMode)?.hint

  return (
    <Modal
      open={open}
      title="发现与加入设置"
      okText="保存"
      confirmLoading={save.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
      destroyOnClose
    >
      <Form
        form={form}
        layout="vertical"
        onFinish={(values) => save.mutate(values)}
      >
        <Form.Item
          name="searchable"
          label="允许被发现"
          valuePropName="checked"
          extra="开启后会出现在「发现协作组」列表，可被其他用户搜索到。"
        >
          <Switch />
        </Form.Item>
        <Form.Item
          name="join_mode"
          label="加入方式"
          rules={[{ required: true }]}
          extra={hint}
        >
          <Select
            options={JOIN_MODE_OPTIONS.map(({ value, label }) => ({ value, label }))}
          />
        </Form.Item>
      </Form>
      <Typography.Text type="secondary" style={{ fontSize: 12 }}>
        只有群主可以修改；关闭加入时，待审批的入组申请会自动失效。
      </Typography.Text>
    </Modal>
  )
}
