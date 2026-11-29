import { useMemo, useState } from 'react'
import { Button, Input, Select, Space } from 'antd'

import type { Group } from '../types'

interface Props {
  groups: Group[]
  excludeId?: string
  value?: string
  onChange?: (value?: string) => void
  placeholder?: string
  disabled?: boolean
}

/** 从「我可见的组」里选目标组；目标不可见时可切换为手填组 ID。 */
export function GroupSelect({
  groups,
  excludeId,
  value,
  onChange,
  placeholder = '选择协作组',
  disabled,
}: Props) {
  const [manual, setManual] = useState(false)
  const options = useMemo(
    () => groups
      .filter((group) => group.id !== excludeId)
      .map((group) => ({
        value: group.id,
        label: group.status === 'archived' ? `${group.name}（已归档）` : group.name,
      })),
    [excludeId, groups],
  )

  if (options.length === 0 || manual) {
    return (
      <Space.Compact style={{ width: '100%' }}>
        <Input
          value={value}
          onChange={(event) => onChange?.(event.target.value || undefined)}
          placeholder="输入目标协作组 ID"
          disabled={disabled}
          allowClear
        />
        {options.length > 0 && (
          <Button onClick={() => setManual(false)}>选择</Button>
        )}
      </Space.Compact>
    )
  }

  return (
    <Space.Compact style={{ width: '100%' }}>
      <Select
        value={value}
        onChange={onChange}
        options={options}
        placeholder={placeholder}
        allowClear
        disabled={disabled}
        showSearch
        optionFilterProp="label"
        style={{ flex: 1 }}
      />
      <Button onClick={() => setManual(true)}>手填</Button>
    </Space.Compact>
  )
}
