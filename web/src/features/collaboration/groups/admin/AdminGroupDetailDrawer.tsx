import { Alert, Button, Descriptions, Space, Spin, Tag, Typography } from 'antd'
import dayjs from 'dayjs'

import { DetailDrawer, IconRestore, IconTrashX } from '@shared/ui'

import { GROUP_STATUS_COLOR, GROUP_STATUS_LABEL } from '../constants'
import { useAdminGroup } from '../hooks'
import type { Group } from '../types'

interface Props {
  open: boolean
  groupId?: string
  canRestore: boolean
  canHardDelete: boolean
  onClose: () => void
  onRestore: (group: Group) => void
  onHardDelete: (group: Group) => void
}

const formatTime = (value: string | null) =>
  value ? dayjs(value).format('YYYY-MM-DD HH:mm:ss') : '-'

/** 管理侧组详情（基础字段；成员/关系/资源后续按需扩展）。 */
export function AdminGroupDetailDrawer({
  open,
  groupId,
  canRestore,
  canHardDelete,
  onClose,
  onRestore,
  onHardDelete,
}: Props) {
  const { data, isLoading, error } = useAdminGroup(open ? groupId : undefined)

  return (
    <DetailDrawer
      open={open}
      title={data ? `协作组详情 · ${data.name}` : '协作组详情'}
      onClose={onClose}
    >
      {isLoading ? (
        <Spin />
      ) : error ? (
        <Alert type="error" showIcon message={error.message} />
      ) : data ? (
        <>
          {data.deleted_at && (
            <Alert
              type="warning"
              showIcon
              style={{ marginBottom: 16 }}
              message="该组已解散"
              description="恢复会复活组及随解散级联软删的成员 / 关系；彻底删除不可恢复。"
              action={
                <Space direction="vertical">
                  <Button
                    size="small"
                    disabled={!canRestore}
                    icon={<IconRestore size={14} />}
                    onClick={() => onRestore(data)}
                  >
                    恢复
                  </Button>
                  <Button
                    size="small"
                    danger
                    disabled={!canHardDelete}
                    icon={<IconTrashX size={14} />}
                    onClick={() => onHardDelete(data)}
                  >
                    彻底删除
                  </Button>
                </Space>
              }
            />
          )}
          <Descriptions column={1} bordered size="small">
            <Descriptions.Item label="组 ID">
              <Typography.Text copyable={{ text: data.id }}>{data.id}</Typography.Text>
            </Descriptions.Item>
            <Descriptions.Item label="组名">{data.name}</Descriptions.Item>
            <Descriptions.Item label="描述">{data.description || '-'}</Descriptions.Item>
            <Descriptions.Item label="Owner">
              <Space size={4}>
                <Tag color={data.owner.kind === 'user' ? 'blue' : 'purple'}>
                  {data.owner.kind === 'user' ? '用户' : '组'}
                </Tag>
                <span>{data.owner.name ?? data.owner.id}</span>
              </Space>
            </Descriptions.Item>
            <Descriptions.Item label="状态">
              <Tag color={GROUP_STATUS_COLOR[data.status]}>
                {GROUP_STATUS_LABEL[data.status]}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label="创建时间">{formatTime(data.created_at)}</Descriptions.Item>
            <Descriptions.Item label="更新时间">{formatTime(data.updated_at)}</Descriptions.Item>
            <Descriptions.Item label="删除时间">{formatTime(data.deleted_at)}</Descriptions.Item>
          </Descriptions>
        </>
      ) : null}
    </DetailDrawer>
  )
}
