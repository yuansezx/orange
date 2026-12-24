import type { ReactNode } from 'react'

import { colorTokens } from '@shared/theme/tokens'

interface Props {
  children: ReactNode
}

/** 把批量操作条与表格包成一个视觉容器，避免操作条像独立的一行。 */
export function TablePanel({ children }: Props) {
  return (
    <div
      style={{
        background: colorTokens.bgContainer,
        border: `1px solid ${colorTokens.borderSecondary}`,
        borderRadius: 8,
        padding: 12,
      }}
    >
      {children}
    </div>
  )
}
