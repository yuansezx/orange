import { DetailDrawer } from '@shared/ui'

import { useGroupPreview } from '../hooks'
import { DiscoverGroupDetailContent } from './DiscoverGroupDetailContent'

interface Props {
  groupId?: string
  open: boolean
  onClose: () => void
}

/** 发现页组详情：非模态抽屉（上下文面板），不遮挡背景列表操作。 */
export function DiscoverGroupDrawer({ groupId, open, onClose }: Props) {
  const { data } = useGroupPreview(open ? groupId : undefined)

  return (
    <DetailDrawer
      open={open}
      title={data ? `协作组 · ${data.name}` : '协作组详情'}
      onClose={onClose}
    >
      {groupId ? <DiscoverGroupDetailContent groupId={groupId} /> : null}
    </DetailDrawer>
  )
}
