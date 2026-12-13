import { Tag } from 'antd'
import type { ReactNode } from 'react'

import { entityColors } from '@shared/theme/tokens'

import { IconBuilding, IconUserCircle, IconUsers, IconWorld } from './icons'

/** 归属来源：部门 / 协作组 / 公开 / 个人。 */
export type SourceKind = 'dept' | 'group' | 'public' | 'personal'

const KIND_LABEL: Record<SourceKind, string> = {
  dept: '部门',
  group: '协作组',
  public: '公开',
  personal: '个人',
}

const KIND_ICON: Record<SourceKind, ReactNode> = {
  dept: <IconBuilding size={12} />,
  group: <IconUsers size={12} />,
  public: <IconWorld size={12} />,
  personal: <IconUserCircle size={12} />,
}

interface SourceTagProps {
  kind: SourceKind
  children: ReactNode
}

/**
 * 归属来源 Tag：颜色 + 前置图标区分类型，文字只放名字（不写「部门：」前缀）。
 * · 部门青灰 / 协作组紫灰来自 `entityColors`（跨 workspace 一致）；公开 / 个人用中性色。
 * · 图标是颜色之外的第二标识，保证色盲与低对比场景也能辨认。
 * · **可见性不是来源**，不要套这个组件；可见性仍用中性 Tag 或文字。
 */
export function SourceTag({ kind, children }: SourceTagProps) {
  const tone = kind === 'dept' || kind === 'group' ? entityColors[kind] : undefined
  return (
    <Tag
      bordered={false}
      icon={KIND_ICON[kind]}
      title={
        typeof children === 'string' ? `${KIND_LABEL[kind]}：${children}` : undefined
      }
      style={{
        marginInlineEnd: 0,
        ...(tone ? { color: tone.text, background: tone.bg } : {}),
      }}
    >
      {children}
    </Tag>
  )
}
