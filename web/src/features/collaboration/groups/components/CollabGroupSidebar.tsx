import { Button, Empty, Input, Pagination, Spin, Tag, theme } from 'antd'
import { useState } from 'react'

import { IconPlus, IconSearch } from '@shared/ui'
import { layoutTokens } from '@shared/theme/layout'
import { useWorkspacePalette } from '@shared/theme/workspacePaletteContext'

import { GROUP_ROLE_COLOR, GROUP_ROLE_LABEL } from '../constants'
import type { Group } from '../types'
import { CreateGroupModal } from './CreateGroupModal'

interface Props {
  groups: Group[]
  total: number
  loading: boolean
  page: number
  pageSize: number
  selectedId?: string
  keyword: string
  canCreate: boolean
  discoverActive?: boolean
  onDiscover: () => void
  onSearch: (keyword: string) => void
  onPageChange: (page: number) => void
  onSelect: (groupId: string) => void
  onCreated: (group: Group) => void
}

/** 协作组 workspace 侧栏：动态组列表 + 搜索 + 新建。 */
export function CollabGroupSidebar({
  groups,
  total,
  loading,
  page,
  pageSize,
  selectedId,
  keyword,
  canCreate,
  discoverActive,
  onDiscover,
  onSearch,
  onPageChange,
  onSelect,
  onCreated,
}: Props) {
  const palette = useWorkspacePalette()
  const { token } = theme.useToken()
  const [createOpen, setCreateOpen] = useState(false)

  return (
    <aside
      style={{
        height: '100%',
        minWidth: 0,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        borderRight: `1px solid ${palette.navBorder}`,
        background: palette.navBg,
      }}
    >
      <div
        style={{
          height: layoutTokens.headerHeight,
          flexShrink: 0,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 8,
          paddingInline: 16,
          borderBottom: `1px solid ${palette.borderSecondary}`,
          fontWeight: 600,
        }}
      >
        <span>协作组</span>
        <div style={{ display: 'flex', gap: 4 }}>
          <Button
            type={discoverActive ? 'primary' : 'text'}
            size="small"
            icon={<IconSearch size={16} />}
            onClick={onDiscover}
          >
            发现
          </Button>
          {canCreate && (
            <Button
              type="text"
              size="small"
              icon={<IconPlus size={16} />}
              onClick={() => setCreateOpen(true)}
            >
              新建
            </Button>
          )}
        </div>
      </div>

      <div style={{ padding: 12, flexShrink: 0 }}>
        <Input.Search
          key={keyword}
          defaultValue={keyword}
          allowClear
          placeholder="搜索组名"
          onChange={(event) => {
            if (!event.target.value) onSearch('')
          }}
          onSearch={(value) => onSearch(value.trim())}
        />
      </div>

      <div style={{ flex: 1, minHeight: 0, overflow: 'auto', padding: '0 8px 8px' }}>
        {loading ? (
          <Spin style={{ display: 'block', marginTop: 32 }} />
        ) : groups.length === 0 ? (
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description={keyword ? '没有匹配的协作组' : '还没有协作组'}
            style={{ marginTop: 32 }}
          />
        ) : (
          groups.map((group) => {
            const selected = group.id === selectedId
            const textColor = selected ? palette.navSelectedText : palette.text
            const secondaryColor = selected
              ? palette.navSelectedText
              : palette.textSecondary
            return (
              <div
                key={group.id}
                title={group.name}
                onClick={() => onSelect(group.id)}
                style={{
                  padding: '10px 12px',
                  marginBottom: 2,
                  borderRadius: token.borderRadius,
                  cursor: 'pointer',
                  background: selected ? palette.navSelectedBg : undefined,
                  color: textColor,
                }}
              >
                <div
                  style={{
                    fontWeight: 500,
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {group.name}
                </div>
                <div
                  style={{
                    display: 'flex',
                    gap: 6,
                    marginTop: 4,
                    fontSize: 12,
                    color: secondaryColor,
                    overflow: 'hidden',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {group.my_role && (
                    selected ? (
                      <Tag
                        title="我的身份"
                        style={{
                          marginInlineEnd: 0,
                          paddingInline: 6,
                          fontSize: 11,
                          lineHeight: '16px',
                          color: palette.navSelectedText,
                          background: 'transparent',
                          borderColor: palette.navSelectedText,
                        }}
                      >
                        {GROUP_ROLE_LABEL[group.my_role]}
                      </Tag>
                    ) : (
                      <Tag
                        title="我的身份"
                        color={GROUP_ROLE_COLOR[group.my_role]}
                        style={{
                          marginInlineEnd: 0,
                          paddingInline: 6,
                          fontSize: 11,
                          lineHeight: '16px',
                        }}
                      >
                        {GROUP_ROLE_LABEL[group.my_role]}
                      </Tag>
                    )
                  )}
                  {group.status === 'archived' && <span>已归档</span>}
                  <span
                    style={{
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                    }}
                  >
                    群主：{group.owner.name ?? group.owner.id}
                  </span>
                </div>
              </div>
            )
          })
        )}
      </div>

      {total > pageSize && (
        <div style={{ flexShrink: 0, padding: '8px 12px' }}>
          <Pagination
            simple
            size="small"
            current={page}
            pageSize={pageSize}
            total={total}
            onChange={onPageChange}
          />
        </div>
      )}

      <CreateGroupModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={(group) => {
          setCreateOpen(false)
          onCreated(group)
        }}
      />
    </aside>
  )
}
