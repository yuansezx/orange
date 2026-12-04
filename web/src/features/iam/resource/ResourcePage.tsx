import { App, Button, Tooltip } from 'antd'
import { useMemo, useState } from 'react'

import { Platform } from '@shared/platform'

import { BatchActionBar } from '../components/BatchActionBar'
import { TablePanel } from '../components/TablePanel'
import { PermissionFormDialog } from './components/PermissionFormDialog'
import { ResourceFormDrawer } from './components/ResourceFormDrawer'
import { ResourceToolbar } from './components/ResourceToolbar'
import { DeletedPermissionTable } from './components/desktop/DeletedPermissionTable'
import { ResourceTable } from './components/desktop/ResourceTable'
import { DeletedPermissionCardList } from './components/mobile/DeletedPermissionCardList'
import { ResourceCardList } from './components/mobile/ResourceCardList'
import { usePermissions } from './hooks/usePermissions'
import { useResourceMutations } from './hooks/useResourceMutations'
import { useResources } from './hooks/useResources'
import type {
  PermissionFormValues,
  PermissionListItem,
  RecycleKind,
  Resource,
  ResourceFormValues,
  ResourcePermission,
} from './types'

interface ResourceDialogState {
  open: boolean
  mode: 'create' | 'edit'
  resource?: Resource
}

interface PermissionDialogState {
  open: boolean
  mode: 'create' | 'edit'
  resource?: Resource
  permission?: ResourcePermission
}

/**
 * 资源管理页：资源列表 + 行内展开权限。
 * - SYSTEM 条目由代码声明拥有，后台只读（但可在其下新增 CUSTOM 权限）。
 * - CUSTOM 资源/权限可增删改；资源回收站支持恢复与彻底删除。
 * - 权限回收站只列「资源仍存活」的已删权限（随资源删的跟着资源走）。
 */
export default function ResourcePage() {
  const [recycleMode, setRecycleMode] = useState(false)
  const [recycleKind, setRecycleKind] = useState<RecycleKind>('resources')
  const [keyword, setKeyword] = useState('')
  const [selectedResourceIds, setSelectedResourceIds] = useState<string[]>([])
  const [selectedPermissionIds, setSelectedPermissionIds] = useState<string[]>([])
  const [dialog, setDialog] = useState<ResourceDialogState>({ open: false, mode: 'create' })
  const [permissionDialog, setPermissionDialog] = useState<PermissionDialogState>({
    open: false,
    mode: 'create',
  })

  // 回收站内资源展开后要能只读看到其全部权限（含随资源删的）
  const {
    data: resources = [],
    isLoading,
    error,
    refetch,
    isFetching,
  } = useResources(recycleMode, recycleMode)
  const permissionsQuery = usePermissions(
    true,
    recycleMode && recycleKind === 'permissions',
  )
  const mutations = useResourceMutations()
  const { modal } = App.useApp()

  const filteredResources = useMemo(() => {
    const query = keyword.trim().toLowerCase()
    if (!query) return resources
    return resources.filter(
      (resource) =>
        resource.module.toLowerCase().includes(query) ||
        resource.code.toLowerCase().includes(query) ||
        resource.name.toLowerCase().includes(query),
    )
  }, [resources, keyword])

  const filteredPermissions = useMemo(() => {
    const query = keyword.trim().toLowerCase()
    const permissions = permissionsQuery.data ?? []
    if (!query) return permissions
    return permissions.filter(
      (permission) =>
        permission.resource_key.toLowerCase().includes(query) ||
        permission.resource_name.toLowerCase().includes(query) ||
        permission.action.toLowerCase().includes(query) ||
        permission.name.toLowerCase().includes(query) ||
        permission.key.toLowerCase().includes(query),
    )
  }, [permissionsQuery.data, keyword])

  // 对账软删留下的 SYSTEM 墓碑：代码已无声明，只等待清理（不受关键字筛选影响）
  const systemResourceTombstoneIds = resources
    .filter((resource) => resource.resource_type === 'system' && resource.deleted_at)
    .map((resource) => resource.id)
  const systemPermissionTombstoneIds = (permissionsQuery.data ?? [])
    .filter((permission) => permission.permission_type === 'system' && permission.deleted_at)
    .map((permission) => permission.id)

  // 数据 / 筛选变化后剔除已不可见的选中项，避免批量操作作用在隐藏行上。
  const activeResourceIds = selectedResourceIds.filter(
    (id) => filteredResources.some((resource) => resource.id === id),
  )
  const activePermissionIds = selectedPermissionIds.filter(
    (id) => filteredPermissions.some((permission) => permission.id === id),
  )
  // 资源列表里 SYSTEM 只读、不可选；回收站里 SYSTEM 墓碑可批量彻底删除。
  const selectableResourceIds = filteredResources
    .filter((resource) => recycleMode || resource.resource_type === 'custom')
    .map((resource) => resource.id)
  const permissionPageIds = filteredPermissions.map((permission) => permission.id)
  const hasSystemResourceSelected = filteredResources.some(
    (resource) => activeResourceIds.includes(resource.id) && resource.resource_type === 'system',
  )
  const hasSystemPermissionSelected = filteredPermissions.some(
    (permission) =>
      activePermissionIds.includes(permission.id) && permission.permission_type === 'system',
  )

  const clearSelection = () => {
    setSelectedResourceIds([])
    setSelectedPermissionIds([])
  }

  const handleKeywordChange = (value: string) => {
    setKeyword(value)
    clearSelection()
  }

  const handleRecycleModeChange = (value: boolean) => {
    setRecycleMode(value)
    clearSelection()
    if (value) setRecycleKind('resources')
  }

  const handleRecycleKindChange = (value: RecycleKind) => {
    setRecycleKind(value)
    clearSelection()
  }

  const openCreate = () => setDialog({ open: true, mode: 'create' })
  const openEdit = (resource: Resource) => setDialog({ open: true, mode: 'edit', resource })
  const closeResourceDialog = () => setDialog((prev) => ({ ...prev, open: false }))
  const closePermissionDialog = () =>
    setPermissionDialog((prev) => ({ ...prev, open: false }))

  const submitResource = (values: ResourceFormValues) => {
    const description = values.description?.trim() || null
    if (dialog.mode === 'edit' && dialog.resource) {
      mutations.update.mutate(
        {
          id: dialog.resource.id,
          body: { name: values.name.trim(), description, status: values.status },
        },
        { onSuccess: closeResourceDialog },
      )
    } else {
      mutations.create.mutate(
        {
          module: values.module.trim(),
          code: values.code.trim(),
          name: values.name.trim(),
          description,
          status: values.status,
        },
        { onSuccess: closeResourceDialog },
      )
    }
  }

  const submitPermission = (values: PermissionFormValues) => {
    const description = values.description?.trim() || null
    if (permissionDialog.mode === 'edit' && permissionDialog.permission) {
      mutations.updatePerm.mutate(
        {
          id: permissionDialog.permission.id,
          body: {
            name: values.name.trim(),
            description,
            status: values.status,
            surface: values.surface ?? null,
          },
        },
        { onSuccess: closePermissionDialog },
      )
      return
    }
    if (permissionDialog.resource) {
      mutations.createPerm.mutate(
        {
          resource_id: permissionDialog.resource.id,
          action: values.action.trim(),
          name: values.name.trim(),
          description,
          status: values.status,
          surface: values.surface ?? null,
        },
        { onSuccess: closePermissionDialog },
      )
    }
  }

  const confirmDelete = (resource: Resource) =>
    modal.confirm({
      title: `删除资源「${resource.name}」？`,
      content: '其下仍存活的权限会一并软删，可在回收站恢复。',
      okButtonProps: { danger: true },
      onOk: () => mutations.remove.mutateAsync(resource.id),
    })

  const confirmRestore = (resource: Resource) =>
    modal.confirm({
      title: `恢复资源「${resource.name}」？`,
      content: '只恢复随资源一起被删的权限；此前单独删除的权限仍留在权限回收站。',
      onOk: () => mutations.restore.mutateAsync(resource.id),
    })

  const confirmHardDelete = (resource: Resource) => {
    const isSystem = resource.resource_type === 'system'
    return modal.confirm({
      title: isSystem
        ? `清理系统残留「${resource.name}」？`
        : `彻底删除资源「${resource.name}」？`,
      content: isSystem
        ? '代码声明已移除；彻底删除后若重新声明会创建新 id，角色原有授权不会自动恢复。'
        : '会连其下所有权限（含此前单独删除的）一起物理删除，并清理角色引用。',
      okButtonProps: { danger: true },
      onOk: () => mutations.hardDelete.mutateAsync(resource.id),
    })
  }

  const openCreatePermission = (resource: Resource) =>
    setPermissionDialog({ open: true, mode: 'create', resource })

  const openEditPermission = (resource: Resource, permission: ResourcePermission) =>
    setPermissionDialog({ open: true, mode: 'edit', resource, permission })

  const confirmDeletePermission = (_resource: Resource, permission: ResourcePermission) =>
    modal.confirm({
      title: `删除权限「${permission.name}」？`,
      content: '删除后会进入「回收站 · 权限」，可单独恢复。',
      okButtonProps: { danger: true },
      onOk: () => mutations.removePerm.mutateAsync(permission.id),
    })

  const confirmRestoreDeletedPermission = (permission: PermissionListItem) =>
    modal.confirm({
      title: `恢复权限「${permission.name}」？`,
      content: '恢复后角色中已有的该权限引用会重新生效。',
      onOk: () => mutations.restorePerm.mutateAsync(permission.id),
    })

  const confirmHardDeleteDeletedPermission = (permission: PermissionListItem) => {
    const isSystem = permission.permission_type === 'system'
    return modal.confirm({
      title: isSystem
        ? `清理系统残留「${permission.name}」？`
        : `彻底删除权限「${permission.name}」？`,
      content: isSystem
        ? '代码声明已移除；彻底删除后若重新声明会创建新 id，角色原有授权不会自动恢复。'
        : '会同时清理角色中的引用，此操作不可恢复。',
      okButtonProps: { danger: true },
      onOk: () => mutations.hardDeletePerm.mutateAsync(permission.id),
    })
  }

  const changeResourceStatus = (resource: Resource, status: 'active' | 'disabled') =>
    mutations.setStatus.mutate({ id: resource.id, status })

  const changePermissionStatus = (
    _resource: Resource,
    permission: ResourcePermission,
    status: 'active' | 'disabled',
  ) => mutations.setPermStatus.mutate({ id: permission.id, status })

  // 资源 / 权限列表不分页，全选可能超过后端单次上限（100）
  const MAX_BATCH_SIZE = 100
  const ensureBatchSize = (ids: string[]) => {
    if (ids.length <= MAX_BATCH_SIZE) return true
    modal.warning({
      title: '超出单次上限',
      content: `单次最多 ${MAX_BATCH_SIZE} 个，请分批操作。`,
    })
    return false
  }

  const confirmBatchDeleteResources = () => {
    if (!activeResourceIds.length || !ensureBatchSize(activeResourceIds)) return
    modal.confirm({
      title: `批量删除 ${activeResourceIds.length} 个资源？`,
      content: '其下仍存活的权限会一并软删，可在回收站恢复。',
      okText: '删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await mutations.batchRemove.mutateAsync(activeResourceIds)
        setSelectedResourceIds([])
      },
    })
  }

  const confirmBatchRestoreResources = () => {
    if (!activeResourceIds.length || !ensureBatchSize(activeResourceIds)) return
    if (hasSystemResourceSelected) {
      modal.warning({
        title: '无法批量恢复',
        content: '选中的系统条目只能彻底删除，不能恢复。',
      })
      return
    }
    modal.confirm({
      title: `批量恢复 ${activeResourceIds.length} 个资源？`,
      content: '只恢复随资源一起被删的权限；此前单独删除的权限仍留在权限回收站。',
      onOk: async () => {
        await mutations.batchRestore.mutateAsync(activeResourceIds)
        setSelectedResourceIds([])
      },
    })
  }

  const confirmBatchHardDeleteResources = () => {
    if (!activeResourceIds.length || !ensureBatchSize(activeResourceIds)) return
    modal.confirm({
      title: `批量彻底删除 ${activeResourceIds.length} 个资源？`,
      content: (
        <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
          <li>会连其下所有权限（含此前单独删除的）一起物理删除。</li>
          <li>会清理角色中的相关引用。</li>
          <li>此操作不可恢复。</li>
        </ul>
      ),
      okText: '彻底删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await mutations.batchHardDelete.mutateAsync(activeResourceIds)
        setSelectedResourceIds([])
      },
    })
  }

  const confirmBatchRestorePermissions = () => {
    if (!activePermissionIds.length || !ensureBatchSize(activePermissionIds)) return
    if (hasSystemPermissionSelected) {
      modal.warning({
        title: '无法批量恢复',
        content: '选中的系统条目只能彻底删除，不能恢复。',
      })
      return
    }
    modal.confirm({
      title: `批量恢复 ${activePermissionIds.length} 个权限？`,
      content: '恢复后角色中已有的权限引用会重新生效。',
      onOk: async () => {
        await mutations.batchRestorePerm.mutateAsync(activePermissionIds)
        setSelectedPermissionIds([])
      },
    })
  }

  const confirmBatchHardDeletePermissions = () => {
    if (!activePermissionIds.length || !ensureBatchSize(activePermissionIds)) return
    modal.confirm({
      title: `批量彻底删除 ${activePermissionIds.length} 个权限？`,
      content: '会同时清理角色中的引用，此操作不可恢复。',
      okText: '彻底删除',
      okButtonProps: { danger: true },
      onOk: async () => {
        await mutations.batchHardDeletePerm.mutateAsync(activePermissionIds)
        setSelectedPermissionIds([])
      },
    })
  }

  const confirmCleanupSystemTombstones = () => {
    if (recycleKind === 'permissions') {
      if (!systemPermissionTombstoneIds.length) return
      modal.confirm({
        title: `清理 ${systemPermissionTombstoneIds.length} 个系统残留权限？`,
        content: (
          <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
            <li>这些权限已无代码声明、处于回收站，不受当前筛选影响。</li>
            <li>会同时清理角色中的引用。</li>
            <li>若代码之后重新声明，会创建新 id，原角色授权不会自动恢复。</li>
            <li>此操作不可恢复。</li>
          </ul>
        ),
        okText: '清理',
        okButtonProps: { danger: true },
        onOk: async () => {
          await mutations.cleanupSystemPermissions.mutateAsync(systemPermissionTombstoneIds)
          setSelectedPermissionIds([])
        },
      })
      return
    }
    if (!systemResourceTombstoneIds.length) return
    modal.confirm({
      title: `清理 ${systemResourceTombstoneIds.length} 个系统残留资源？`,
      content: (
        <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
          <li>这些资源已无代码声明、处于回收站，不受当前筛选影响。</li>
          <li>会连其下全部权限一起物理删除，并清理角色中的引用。</li>
          <li>若代码之后重新声明，会创建新 id，原角色授权不会自动恢复。</li>
          <li>此操作不可恢复。</li>
        </ul>
      ),
      okText: '清理',
      okButtonProps: { danger: true },
      onOk: async () => {
        await mutations.cleanupSystemResources.mutateAsync(systemResourceTombstoneIds)
        setSelectedResourceIds([])
      },
    })
  }

  const sharedViewProps = {
    resources: filteredResources,
    loading: isLoading,
    error,
    recycleMode,
    statusPendingId: mutations.setStatus.isPending ? mutations.setStatus.variables?.id : undefined,
    permissionStatusPendingId: mutations.setPermStatus.isPending
      ? mutations.setPermStatus.variables?.id
      : undefined,
    onEdit: openEdit,
    onDelete: confirmDelete,
    onRestore: confirmRestore,
    onHardDelete: confirmHardDelete,
    onStatusChange: changeResourceStatus,
    onCreatePermission: openCreatePermission,
    onEditPermission: openEditPermission,
    onDeletePermission: confirmDeletePermission,
    onPermissionStatusChange: changePermissionStatus,
  }

  const deletedPermissionViewProps = {
    permissions: filteredPermissions,
    loading: permissionsQuery.isLoading,
    error: permissionsQuery.error,
    onRestore: confirmRestoreDeletedPermission,
    onHardDelete: confirmHardDeleteDeletedPermission,
  }
  // 桌面表格额外的多选属性（移动端卡片列表不接批量）
  const resourceSelectionProps = {
    selectedRowKeys: activeResourceIds,
    onSelectionChange: setSelectedResourceIds,
  }
  const permissionSelectionProps = {
    selectedRowKeys: activePermissionIds,
    onSelectionChange: setSelectedPermissionIds,
  }

  const pending = mutations.create.isPending || mutations.update.isPending
  const permissionPending = mutations.createPerm.isPending || mutations.updatePerm.isPending
  const showPermissionRecycle = recycleMode && recycleKind === 'permissions'

  return (
    <div>
      <ResourceToolbar
        keyword={keyword}
        recycleMode={recycleMode}
        recycleKind={recycleKind}
        onKeywordChange={handleKeywordChange}
        onRecycleModeChange={handleRecycleModeChange}
        onRecycleKindChange={handleRecycleKindChange}
        onCreate={openCreate}
        systemTombstoneCount={
          recycleKind === 'permissions'
            ? systemPermissionTombstoneIds.length
            : systemResourceTombstoneIds.length
        }
        onCleanupSystemTombstones={confirmCleanupSystemTombstones}
        cleanupPending={
          mutations.cleanupSystemResources.isPending
          || mutations.cleanupSystemPermissions.isPending
        }
      />
      {showPermissionRecycle ? (
        <Platform
          desktop={
            <TablePanel>
              <BatchActionBar
                pageIds={permissionPageIds}
                selectedIds={activePermissionIds}
                onChange={setSelectedPermissionIds}
                onRefresh={permissionsQuery.refetch}
                refreshing={permissionsQuery.isFetching}
              >
                <Tooltip
                  title={hasSystemPermissionSelected ? '系统条目只能彻底删除' : ''}
                >
                  <span>
                    <Button
                      disabled={!activePermissionIds.length || hasSystemPermissionSelected}
                      onClick={confirmBatchRestorePermissions}
                    >
                      批量恢复
                    </Button>
                  </span>
                </Tooltip>
                <Button
                  danger
                  disabled={!activePermissionIds.length}
                  onClick={confirmBatchHardDeletePermissions}
                >
                  批量彻底删除
                </Button>
              </BatchActionBar>
              <DeletedPermissionTable
                {...deletedPermissionViewProps}
                {...permissionSelectionProps}
              />
            </TablePanel>
          }
          mobile={<DeletedPermissionCardList {...deletedPermissionViewProps} />}
        />
      ) : (
        <Platform
          desktop={
            <TablePanel>
              <BatchActionBar
                pageIds={selectableResourceIds}
                selectedIds={activeResourceIds}
                onChange={setSelectedResourceIds}
                onRefresh={refetch}
                refreshing={isFetching}
              >
                {recycleMode ? (
                  <>
                    <Tooltip
                      title={hasSystemResourceSelected ? '系统条目只能彻底删除' : ''}
                    >
                      <span>
                        <Button
                          disabled={!activeResourceIds.length || hasSystemResourceSelected}
                          onClick={confirmBatchRestoreResources}
                        >
                          批量恢复
                        </Button>
                      </span>
                    </Tooltip>
                    <Button
                      danger
                      disabled={!activeResourceIds.length}
                      onClick={confirmBatchHardDeleteResources}
                    >
                      批量彻底删除
                    </Button>
                  </>
                ) : (
                  <Button
                    danger
                    disabled={!activeResourceIds.length}
                    onClick={confirmBatchDeleteResources}
                  >
                    批量删除
                  </Button>
                )}
              </BatchActionBar>
              <ResourceTable {...sharedViewProps} {...resourceSelectionProps} />
            </TablePanel>
          }
          mobile={<ResourceCardList {...sharedViewProps} />}
        />
      )}
      <ResourceFormDrawer
        open={dialog.open}
        mode={dialog.mode}
        initial={dialog.resource}
        pending={pending}
        onSubmit={submitResource}
        onClose={closeResourceDialog}
      />
      <PermissionFormDialog
        open={permissionDialog.open}
        mode={permissionDialog.mode}
        initial={permissionDialog.permission}
        pending={permissionPending}
        onSubmit={submitPermission}
        onClose={closePermissionDialog}
      />
    </div>
  )
}
