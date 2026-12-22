import { useState } from 'react'
import dayjs from 'dayjs'
import { Alert, App, Button, Empty, List, Segmented, Space, Tag, Typography } from 'antd'

import { userChoiceLabel } from '@shared/ui'

import * as api from '../api'
import {
  JOIN_REQUEST_STATUS_COLOR,
  JOIN_REQUEST_STATUS_LABEL,
} from '../constants'
import { useCollabMutation, useJoinRequests } from '../hooks'
import type { Group, GroupJoinRequest, JoinRequestStatus } from '../types'

type StatusFilter = 'pending' | 'all'

interface Props {
  group: Group
}

/** 组详情「入组申请」Tab：manager+ 查看 / 审批。 */
export function GroupJoinRequestPanel({ group }: Props) {
  const { modal } = App.useApp()
  const [filter, setFilter] = useState<StatusFilter>('pending')
  const status: JoinRequestStatus | undefined =
    filter === 'pending' ? 'pending' : undefined
  const { data = [], isLoading, error } = useJoinRequests(group.id, status)

  const approve = useCollabMutation(
    (requestId: string) => api.approveJoinRequest(group.id, requestId),
    { successMessage: '已通过，成员已加入' },
  )
  const reject = useCollabMutation(
    (requestId: string) => api.rejectJoinRequest(group.id, requestId),
    { successMessage: '已拒绝' },
  )

  const confirmReject = (request: GroupJoinRequest) => modal.confirm({
    title: '拒绝该入组申请？',
    content: '拒绝后申请人需要重新提交申请。',
    okButtonProps: { danger: true },
    onOk: () => reject.mutateAsync(request.id),
  })

  return (
    <Space direction="vertical" size={12} style={{ width: '100%' }}>
      <Segmented
        value={filter}
        options={[
          { value: 'pending', label: '待审批' },
          { value: 'all', label: '全部' },
        ]}
        onChange={(value) => setFilter(value as StatusFilter)}
      />

      {error ? (
        <Alert type="error" showIcon message={error.message} />
      ) : data.length === 0 ? (
        <Empty description={filter === 'pending' ? '没有待审批的入组申请' : '没有入组申请'} />
      ) : (
        <List
          loading={isLoading}
          dataSource={data}
          renderItem={(request) => {
            const applicantLabel = request.applicant
              ? userChoiceLabel(request.applicant.username, request.applicant.nickname)
              : request.user_id
            return (
              <List.Item
                actions={request.status === 'pending' ? [
                  <Button
                    key="approve"
                    size="small"
                    type="primary"
                    loading={approve.isPending && approve.variables === request.id}
                    onClick={() => approve.mutate(request.id)}
                  >
                    通过
                  </Button>,
                  <Button
                    key="reject"
                    size="small"
                    danger
                    loading={reject.isPending && reject.variables === request.id}
                    onClick={() => confirmReject(request)}
                  >
                    拒绝
                  </Button>,
                ] : []}
              >
                <List.Item.Meta
                  title={(
                    <Space size={6} wrap>
                      <span>{applicantLabel}</span>
                      <Tag color={JOIN_REQUEST_STATUS_COLOR[request.status]}>
                        {JOIN_REQUEST_STATUS_LABEL[request.status]}
                      </Tag>
                    </Space>
                  )}
                  description={(
                    <Space direction="vertical" size={2}>
                      <Typography.Text type="secondary">
                        申请时间：{dayjs(request.created_at).format('YYYY-MM-DD HH:mm')}
                      </Typography.Text>
                      {request.message && (
                        <Typography.Text>申请说明：{request.message}</Typography.Text>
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
            )
          }}
        />
      )}
    </Space>
  )
}
