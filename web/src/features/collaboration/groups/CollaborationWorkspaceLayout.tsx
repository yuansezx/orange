import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { Outlet, useLocation, useMatch, useNavigate } from 'react-router-dom'

import { usePermission } from '@features/auth'
import type { WorkspaceDescriptor } from '@shared/navigation'
import { Platform } from '@shared/platform'
import { WorkspaceContextPanel } from '@shared/shell'
import { layoutTokens } from '@shared/theme/layout'
import { useWorkspacePalette } from '@shared/theme/workspacePaletteContext'

import CollaborationPage from './CollaborationPage'
import { CollabGroupSidebar } from './components/CollabGroupSidebar'
import { useGroups } from './hooks'
import type { CollabWorkspaceContext, Group } from './types'

const FEATURE_PATH = 'collaboration/groups'
const PAGE_SIZE = 20
const SIDEBAR_WIDTH = 300

interface Props {
  workspace: WorkspaceDescriptor
}

/**
 * 协作组 workspace 自定义布局：
 * - 桌面：动态组列表作为 workspace 侧栏，右侧渲染组详情；
 * - 移动端：暂沿用原 CollaborationPage（列表 + 详情堆叠），后续再改。
 */
export default function CollaborationWorkspaceLayout({ workspace }: Props) {
  return (
    <Platform
      desktop={<DesktopLayout workspace={workspace} />}
      mobile={<MobileLayout />}
    />
  )
}

function DesktopLayout({ workspace }: Props) {
  const basePath = `/${workspace.basePath}/${FEATURE_PATH}`
  const discoverPath = `${basePath}/discover`
  const location = useLocation()
  const isDiscover = location.pathname === discoverPath
    || location.pathname.startsWith(`${discoverPath}/`)
  const match = useMatch(`${basePath}/:groupId`)
  const selectedId = isDiscover ? undefined : match?.params.groupId
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { can } = usePermission()
  const palette = useWorkspacePalette()

  const [page, setPage] = useState(1)
  const [keyword, setKeyword] = useState('')
  const { data, isLoading, isFetching } = useGroups({
    page,
    page_size: PAGE_SIZE,
    keyword: keyword || undefined,
  })
  const groups = useMemo(() => data?.data ?? [], [data])
  const total = data?.total ?? 0
  const canCreate = can('collaboration:group:create')

  // MVP：默认选中第一个组（当前按创建时间倒序）；后续改为最近活动 / 记住上次访问。
  // 等列表刷新完成再选，避免解散 / 退出后把已失效的组又选回来。
  useEffect(() => {
    if (!selectedId && !isDiscover && !isFetching && groups.length > 0) {
      navigate(`${basePath}/${groups[0].id}`, { replace: true })
    }
  }, [selectedId, isDiscover, isFetching, groups, basePath, navigate])

  const selectGroup = (groupId: string) => {
    navigate(`${basePath}/${groupId}`)
  }

  const handleCreated = (group: Group) => {
    queryClient.setQueryData(['collab', 'group', group.id], group)
    setKeyword('')
    setPage(1)
    selectGroup(group.id)
  }

  const context: CollabWorkspaceContext = { groups, basePath }

  return (
    <>
      <div
        style={{
          height: '100%',
          display: 'grid',
          gridTemplateColumns: `${SIDEBAR_WIDTH}px minmax(0, 1fr)`,
          overflow: 'hidden',
        }}
      >
        <CollabGroupSidebar
          groups={groups}
          total={total}
          loading={isLoading}
          page={page}
          pageSize={PAGE_SIZE}
          selectedId={selectedId}
          keyword={keyword}
          canCreate={canCreate}
          discoverActive={isDiscover}
          onDiscover={() => navigate(discoverPath)}
          onSearch={(value) => {
            setKeyword(value)
            setPage(1)
          }}
          onPageChange={setPage}
          onSelect={selectGroup}
          onCreated={handleCreated}
        />
        <main
          style={{
            minWidth: 0,
            overflow: 'auto',
            padding: layoutTokens.contentPadding,
            background: palette.canvasBg,
          }}
        >
          <Outlet context={context} />
        </main>
      </div>
      <WorkspaceContextPanel />
    </>
  )
}

function MobileLayout() {
  const palette = useWorkspacePalette()
  return (
    <>
      <div
        style={{
          height: '100%',
          overflow: 'auto',
          padding: layoutTokens.mobileContentPadding,
          background: palette.canvasBg,
        }}
      >
        <CollaborationPage />
      </div>
      <WorkspaceContextPanel />
    </>
  )
}
