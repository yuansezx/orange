import { Alert, Button, Card, Empty } from 'antd'
import { useNavigate, useOutletContext, useParams, useSearchParams } from 'react-router-dom'

import { GroupDetailPanel } from './components/GroupDetailPanel'
import { useGroup } from './hooks'
import type { CollabWorkspaceContext } from './types'

/** 协作组详情路由页（workspace 侧栏选中后渲染）。 */
export default function GroupDetailPage() {
  const { groupId } = useParams<{ groupId: string }>()
  const { groups, basePath } = useOutletContext<CollabWorkspaceContext>()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const tab = params.get('tab') ?? 'overview'
  const { data: group, isLoading, error } = useGroup(groupId)

  if (!groupId) {
    return (
      <Card>
        <Empty description="选择或创建一个协作组" />
      </Card>
    )
  }

  if (isLoading) {
    return <Card loading />
  }

  if (error || !group) {
    return (
      <Alert
        type="error"
        showIcon
        message="协作组不存在或无权访问"
        description={error?.message}
        action={(
          <Button size="small" onClick={() => navigate(basePath, { replace: true })}>
            返回组列表
          </Button>
        )}
      />
    )
  }

  const changeTab = (nextTab: string) => {
    const next = new URLSearchParams(params)
    if (nextTab === 'overview') next.delete('tab')
    else next.set('tab', nextTab)
    setParams(next, { replace: true })
  }

  return (
    <GroupDetailPanel
      group={group}
      groups={groups}
      tab={tab}
      onTabChange={changeTab}
      onDissolved={() => navigate(basePath, { replace: true })}
    />
  )
}
