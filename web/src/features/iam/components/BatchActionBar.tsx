import { Button, Checkbox } from 'antd'
import type { ReactNode } from 'react'

import { IconRefresh } from '@shared/ui'

interface Props {
  /** 当前页可选择的 id；全选只作用于当前页。 */
  pageIds: string[]
  /** 当前已选 id（通常由页面过滤掉过期 id）。 */
  selectedIds: string[]
  onChange: (ids: string[]) => void
  onRefresh: () => void
  refreshing?: boolean
  /** 批量动作按钮；由页面按权限和回收站模式提供。 */
  children?: ReactNode
}

/**
 * 批量操作条：常驻在工具栏与表格之间，**不随选择状态出现/消失**，避免表格位移。
 * 全选只作用于当前页（跨页选择暂不支持）。
 */
export function BatchActionBar({
  pageIds,
  selectedIds,
  onChange,
  onRefresh,
  refreshing,
  children,
}: Props) {
  const allSelected = pageIds.length > 0 && selectedIds.length === pageIds.length
  const someSelected = selectedIds.length > 0 && !allSelected

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 12,
        minHeight: 32,
        marginBottom: 12,
      }}
    >
      <Checkbox
        checked={allSelected}
        indeterminate={someSelected}
        onChange={(event) => onChange(event.target.checked ? pageIds : [])}
      >
        全选当前页
      </Checkbox>
      <span style={{ color: '#999' }}>
        已选 {selectedIds.length} 项（本页 {pageIds.length} 条）
      </span>
      {children}
      <Button
        icon={<IconRefresh size={16} />}
        onClick={onRefresh}
        loading={refreshing}
        style={{ marginLeft: 'auto' }}
      >
        刷新
      </Button>
    </div>
  )
}
