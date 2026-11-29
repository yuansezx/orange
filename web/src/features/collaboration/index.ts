import { createElement, lazy } from 'react'

import type { FeatureModule } from '@shared/navigation'
import { IconUsers } from '@shared/ui'

const CollaborationPage = lazy(() => import('./groups/CollaborationPage'))

/** collaboration 模块门面：自成一 workspace，用户侧入口为协作组工作台。 */
export const feature: FeatureModule = {
  name: 'collaboration',
  label: '协作',
  icon: createElement(IconUsers, { size: 20 }),
  workspace: {
    key: 'collab',
    label: '协作',
    basePath: 'collab',
    systemSidebarBehavior: 'push',
  },
  groups: [
    {
      key: 'collaboration',
      label: '协作',
      icon: createElement(IconUsers, { size: 16 }),
      links: [
        {
          key: 'collaboration-groups',
          label: '协作组',
          path: 'groups',
          permission: 'collaboration:group:read',
          icon: createElement(IconUsers, { size: 16 }),
          element: createElement(CollaborationPage),
        },
      ],
    },
  ],
}
