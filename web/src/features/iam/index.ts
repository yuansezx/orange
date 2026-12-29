import { createElement, lazy } from 'react'

import type { FeatureModule } from '@shared/navigation'
import {
  IconBox,
  IconDevices,
  IconKey,
  IconShieldLock,
  IconSitemap,
  IconUserCircle,
  IconUsers,
} from '@shared/ui'

const UserPage = lazy(() => import('./user/UserPage'))
const SessionPage = lazy(() => import('./session/SessionPage'))
const RolePage = lazy(() => import('./role/RolePage'))
const DeptPage = lazy(() => import('./dept/DeptPage'))
const ResourcePage = lazy(() => import('./resource/ResourcePage'))
const ApiKeyPage = lazy(() => import('./apiKey/AdminApiKeysPage'))
const ProfileSettingsPage = lazy(() => import('./settings/ProfilePage'))
const SecuritySettingsPage = lazy(() => import('./settings/SecurityPage'))
const SessionsSettingsPage = lazy(() => import('./settings/SessionsPage'))
const MyApiKeysPage = lazy(() => import('./apiKey/MyApiKeysPage'))

// 用户偏好（纯呈现覆盖值）hook：经门面导出供其他 feature 消费
export { PREFERENCE_CLIENT_SHARED, PREFERENCE_CLIENT_WEB } from './preference/constants'
export { useUserPreference } from './preference/hooks/useUserPreference'
export type {
  UseUserPreferenceOptions,
  UseUserPreferenceResult,
} from './preference/hooks/useUserPreference'
export type { JsonValue, UserPreference } from './preference/types'

/**
 * iam 模块门面：管理侧走平台统一的 `admin` 通道（`/admin/iam/...`）；
 * 菜单项同时承载路由，`permission` 为管理侧 `admin_*` 功能码。
 * 用户侧目录（`GET /api/iam/users`）供 collaboration 等选择器使用，不在这里出菜单。
 *
 * 导出的名字固定为 `feature`：组合根按此名自动发现模块型切片（见 `app/routes.ts`）。
 */
export const feature: FeatureModule = {
  name: 'iam',
  label: '权限管理',
  // 后台管理 sidebar 分组排序：权限管理 0（与 ADMIN_WORKSPACE 的 0 作用于不同列表）。
  order: 0,
  icon: createElement(IconShieldLock, { size: 20 }),
  settings: [
    {
      key: 'iam-account',
      label: '账号与安全',
      links: [
        {
          key: 'iam-account-profile',
          label: '个人资料',
          path: 'profile',
          icon: createElement(IconUserCircle, { size: 16 }),
          element: createElement(ProfileSettingsPage),
        },
        {
          key: 'iam-account-security',
          label: '安全设置',
          path: 'security',
          icon: createElement(IconShieldLock, { size: 16 }),
          element: createElement(SecuritySettingsPage),
        },
        {
          key: 'iam-account-sessions',
          label: '在线设备',
          path: 'sessions',
          icon: createElement(IconDevices, { size: 16 }),
          element: createElement(SessionsSettingsPage),
        },
        {
          key: 'iam-account-api-keys',
          label: 'API 密钥',
          path: 'api-keys',
          icon: createElement(IconKey, { size: 16 }),
          element: createElement(MyApiKeysPage),
        },
      ],
    },
  ],
  admin: [
    {
      key: 'iam',
      label: '权限管理',
      icon: createElement(IconShieldLock, { size: 16 }),
      links: [
        {
          key: 'iam-user',
          label: '用户管理',
          path: 'users',
          permission: 'iam:user:admin_read',
          icon: createElement(IconUsers, { size: 16 }),
          element: createElement(UserPage),
        },
        {
          key: 'iam-session',
          label: '在线会话',
          path: 'sessions',
          permission: 'iam:current_user:admin_read_sessions',
          icon: createElement(IconDevices, { size: 16 }),
          element: createElement(SessionPage),
        },
        {
          key: 'iam-role',
          label: '角色管理',
          path: 'roles',
          permission: 'iam:role:admin_read',
          icon: createElement(IconShieldLock, { size: 16 }),
          element: createElement(RolePage),
        },
        {
          key: 'iam-dept',
          label: '部门管理',
          path: 'depts',
          permission: 'iam:dept:admin_read',
          icon: createElement(IconSitemap, { size: 16 }),
          element: createElement(DeptPage),
        },
        {
          key: 'iam-resource',
          label: '资源管理',
          path: 'resources',
          permission: 'iam:resource:admin_read',
          icon: createElement(IconBox, { size: 16 }),
          element: createElement(ResourcePage),
        },
        {
          key: 'iam-api-key',
          label: 'API 密钥',
          path: 'api-keys',
          permission: 'iam:api_key:admin_read',
          icon: createElement(IconKey, { size: 16 }),
          element: createElement(ApiKeyPage),
        },
      ],
    },
  ],
}
