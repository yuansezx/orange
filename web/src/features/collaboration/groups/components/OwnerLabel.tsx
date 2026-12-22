import { Typography } from 'antd'

import { SourceTag, UserAvatar } from '@shared/ui'

import type { GroupOwner } from '../types'

interface Props {
  owner: GroupOwner
  size?: number
  secondary?: boolean
}

/** 群主展示：用户群主 = 头像 + 名称（等行高居中对齐）；组群主 = SourceTag。 */
export function OwnerLabel({ owner, size = 20, secondary = false }: Props) {
  const name = owner.name ?? owner.id
  if (owner.kind === 'group') {
    return <SourceTag kind="group">{name}</SourceTag>
  }
  return (
    <span
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 6,
      }}
    >
      <UserAvatar name={name} src={owner.avatar_url} size={size} />
      <Typography.Text
        type={secondary ? 'secondary' : undefined}
        style={{ lineHeight: `${size}px` }}
      >
        {name}
      </Typography.Text>
    </span>
  )
}
