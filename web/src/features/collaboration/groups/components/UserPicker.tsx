import { useMemo, useState } from 'react'
import { Button, Input, Select, Space, Spin, Typography } from 'antd'

import { userChoiceLabel } from '@shared/ui'

import { useIamUsers } from '../hooks'

interface Props {
  value?: string
  onChange?: (value?: string) => void
  placeholder?: string
  disabled?: boolean
}

/**
 * 用户选择器：优先用 iam 用户目录搜索（需要 `iam:user:read`）；
 * 目录不可用或目标不在列表时，可切换为手填用户 ID。
 */
export function UserPicker({
  value,
  onChange,
  placeholder = '搜索用户',
  disabled,
}: Props) {
  const [keyword, setKeyword] = useState('')
  const [manual, setManual] = useState(false)
  const { data = [], isFetching, isError } = useIamUsers(keyword)

  const options = useMemo(
    () => data.map((user) => ({
      value: user.id,
      label: userChoiceLabel(user.username, user.nickname),
    })),
    [data],
  )

  if (isError || manual) {
    return (
      <div>
        <Space.Compact style={{ width: '100%' }}>
          <Input
            value={value}
            onChange={(event) => onChange?.(event.target.value || undefined)}
            placeholder="输入用户 ID（UUID）"
            disabled={disabled}
            allowClear
          />
          {!isError && (
            <Button onClick={() => setManual(false)}>选择</Button>
          )}
        </Space.Compact>
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          {isError
            ? '当前账号无 iam 用户目录权限，暂用手填用户 ID。'
            : '目标不在列表中时可手填用户 ID。'}
        </Typography.Text>
      </div>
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
        filterOption={false}
        onSearch={setKeyword}
        loading={isFetching}
        notFoundContent={isFetching ? <Spin size="small" /> : null}
        style={{ flex: 1 }}
      />
      <Button onClick={() => setManual(true)}>手填</Button>
    </Space.Compact>
  )
}
