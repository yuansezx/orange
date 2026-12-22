import { createElement, lazy } from 'react'

import type { FeatureModule } from '@shared/navigation'
import { IconSearch, IconShieldLock, IconUsers } from '@shared/ui'

const CollaborationWorkspaceLayout = lazy(
  () => import('./groups/CollaborationWorkspaceLayout'),
)
const GroupsIndexPage = lazy(() => import('./groups/GroupsIndexPage'))
const GroupDetailPage = lazy(() => import('./groups/GroupDetailPage'))
const DiscoverGroupsPage = lazy(() => import('./groups/DiscoverGroupsPage'))
const DiscoverGroupDetailPage = lazy(
  () => import('./groups/DiscoverGroupDetailPage'),
)
const AdminGroupsPage = lazy(() => import('./groups/admin/AdminGroupsPage'))

/** collaboration 模块门面：自成一 workspace，用户侧入口为协作组工作台。 */
export const feature: FeatureModule = {
  name: 'collaboration',
  label: '协作',
  order: 1,
  icon: createElement(IconUsers, { size: 20 }),
  workspace: {
    key: 'collab',
    label: '协作组',
    basePath: 'collab',
    order: 1,
    systemSidebarBehavior: 'push',
    layout: CollaborationWorkspaceLayout,
  },
  groups: [
    {
      key: 'collaboration',
      label: '协作组',
      icon: createElement(IconUsers, { size: 16 }),
      links: [
        {
          key: 'collaboration-groups',
          label: '协作组',
          path: 'groups',
          permission: 'collaboration:group:read',
          icon: createElement(IconUsers, { size: 16 }),
          element: createElement(GroupsIndexPage),
        },
        {
          key: 'collaboration-group-detail',
          label: '协作组详情',
          path: 'groups/:groupId',
          hidden: true,
          permission: 'collaboration:group:read',
          element: createElement(GroupDetailPage),
        },
        {
          key: 'collaboration-discover',
          label: '发现协作组',
          path: 'groups/discover',
          permission: 'collaboration:group:read',
          icon: createElement(IconSearch, { size: 16 }),
          element: createElement(DiscoverGroupsPage),
        },
        {
          key: 'collaboration-discover-detail',
          label: '协作组预览',
          path: 'groups/discover/:groupId',
          hidden: true,
          permission: 'collaboration:group:read',
          element: createElement(DiscoverGroupDetailPage),
        },
      ],
    },
  ],
  // 管理页贡献到平台统一的 ADMIN_WORKSPACE（/admin/collaboration/groups）。
  admin: [
    {
      key: 'collaboration-admin',
      label: '协作管理',
      icon: createElement(IconShieldLock, { size: 16 }),
      links: [
        {
          key: 'collaboration-admin-groups',
          label: '协作组管理',
          path: 'groups',
          permission: 'collaboration:group:admin_read',
          icon: createElement(IconUsers, { size: 16 }),
          element: createElement(AdminGroupsPage),
        },
      ],
    },
  ],
}
