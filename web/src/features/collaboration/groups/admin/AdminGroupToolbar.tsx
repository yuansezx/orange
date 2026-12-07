import { Button, Input, Select, Space } from 'antd'

import { IconRefresh, RecycleModeSwitch } from '@shared/ui'

import { GROUP_STATUS_LABEL } from '../constants'
import type { GroupStatus } from '../types'

const STATUS_OPTIONS = Object.entries(GROUP_STATUS_LABEL).map(([value, label]) => ({
  value,
  label,
}))

interface Props {
  keyword: string
  status?: GroupStatus
  recycleMode: boolean
  refreshing?: boolean
  onKeywordChange: (keyword: string) => void
  onStatusChange: (status?: GroupStatus) => void
  onRecycleModeChange: (recycleMode: boolean) => void
  onRefresh: () => void
}

/** 管理侧组列表工具栏：回收站切换 + 名称/描述搜索 + 状态筛选。 */
export function AdminGroupToolbar({
  keyword,
  status,
  recycleMode,
  refreshing,
  onKeywordChange,
  onStatusChange,
  onRecycleModeChange,
  onRefresh,
}: Props) {
  return (
    <Space style={{ display: 'flex', marginBottom: 16, flexWrap: 'wrap' }} size={12}>
      <RecycleModeSwitch value={recycleMode} onChange={onRecycleModeChange} />
      <Input.Search
        allowClear
        defaultValue={keyword}
        placeholder="搜索 组名 / 描述"
        style={{ width: 280, maxWidth: '100%' }}
        onSearch={(value) => onKeywordChange(value.trim())}
        onChange={(event) => {
          if (!event.target.value) onKeywordChange('')
        }}
      />
      <Select
        allowClear
        placeholder="状态"
        style={{ width: 120 }}
        value={status}
        options={STATUS_OPTIONS}
        onChange={onStatusChange}
      />
      {!recycleMode && (
        <Button
          icon={<IconRefresh size={16} />}
          onClick={onRefresh}
          loading={refreshing}
        >
          刷新
        </Button>
      )}
    </Space>
  )
}
