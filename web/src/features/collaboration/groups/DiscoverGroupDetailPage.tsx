import { Button, Card, Empty } from 'antd'
import { useNavigate, useOutletContext, useParams } from 'react-router-dom'

import { DiscoverGroupDetailContent } from './components/DiscoverGroupDetailContent'
import type { CollabWorkspaceContext } from './types'

/** 单个组的公开预览路由页（可被链接直接访问；发现页列表点击走非模态抽屉）。 */
export default function DiscoverGroupDetailPage() {
  const { groupId } = useParams<{ groupId: string }>()
  const navigate = useNavigate()
  const { basePath } = useOutletContext<CollabWorkspaceContext>()

  if (!groupId) {
    return (
      <Card>
        <Empty description="缺少协作组 ID" />
      </Card>
    )
  }

  return (
    <Card
      title="协作组详情"
      extra={(
        <Button size="small" onClick={() => navigate(`${basePath}/discover`)}>
          返回发现
        </Button>
      )}
    >
      <DiscoverGroupDetailContent groupId={groupId} />
    </Card>
  )
}
