import { Card, Empty } from 'antd'
import { useOutletContext } from 'react-router-dom'

import type { CollabWorkspaceContext } from './types'

/** 协作组 workspace 首页：有组时布局会自动选中第一个；这里主要承接空态。 */
export default function GroupsIndexPage() {
  const { groups } = useOutletContext<CollabWorkspaceContext>()

  return (
    <Card>
      <Empty
        description={groups.length > 0 ? '选择左侧的协作组' : '还没有协作组，点击左侧「新建」创建'}
      />
    </Card>
  )
}
