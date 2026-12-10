from collections.abc import Iterable
from datetime import UTC, datetime

from loguru import logger

from app.core.application.dto import RequestMeta
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType
from app.core.domain.value_objects import EventId
from app.core.exceptions import BusinessBaseException
from app.iam.application.common.decorators import requires_permission
from app.iam.application.common.dto import AuditOut
from app.iam.application.common.ports import AuditLogWriterPort
from app.iam.application.common.queries import UsersAffectedByPermissionChangeQuery
from app.iam.application.common.services import AuditService
from app.iam.application.resource.dto import (
    CatalogModuleOut,
    CatalogOut,
    CatalogPermissionOut,
    CatalogResourceOut,
    CreatePermissionIn,
    CreateResourceIn,
    PermissionHardDeleteSnapshot,
    PermissionListItemOut,
    PermissionOut,
    RegisterResourceIn,
    ResourceHardDeleteSnapshot,
    ResourceOut,
    UpdatePermissionIn,
    UpdateResourceIn,
)
from app.iam.application.resource.exceptions import (
    PermissionActionConflictException,
    PermissionNotDeletedException,
    PermissionNotFoundException,
    PermissionResourceDeletedException,
    ResourceCodeConflictException,
    ResourceNotDeletedException,
    ResourceNotFoundException,
    SystemPermissionReadOnlyException,
    SystemResourceReadOnlyException,
)
from app.iam.domain.current_user.entities import CurrentUser
from app.iam.domain.resource.entities import Permission, Resource
from app.iam.domain.resource.enums import SourceTypeEnum
from app.iam.domain.resource.events import ResourceChanged
from app.iam.domain.resource.repositories import ResourceRepository
from app.iam.domain.role.repositories import RoleRepository
from app.iam.domain.shared.enums import StatusEnum
from app.iam.domain.shared.value_objects import PermissionId, ResourceId, UserId


def _resource_out(resource: Resource, audit: AuditOut,
                  permissions: Iterable[PermissionOut] = ()) -> ResourceOut:
    return ResourceOut(
        id=resource.id,
        module=resource.module,
        code=resource.code,
        key=resource.full_code(),
        name=resource.name,
        description=resource.description,
        status=resource.status,
        resource_type=resource.resource_type,
        created_at=resource.created_at,
        updated_at=resource.updated_at,
        deleted_at=resource.deleted_at,
        permissions=list(permissions),
        **audit.model_dump(),
    )


def _permission_out(resource: Resource, permission: Permission, audit: AuditOut) -> PermissionOut:
    return PermissionOut(
        id=permission.id,
        resource_id=permission.resource_id,
        action=permission.action,
        key=permission.full_code(resource),
        name=permission.name,
        description=permission.description,
        status=permission.status,
        permission_type=permission.permission_type,
        surface=permission.surface,
        created_at=permission.created_at,
        updated_at=permission.updated_at,
        deleted_at=permission.deleted_at,
        **audit.model_dump(),
    )


def _ensure_custom_resource(resource: Resource) -> None:
    if resource.resource_type is SourceTypeEnum.SYSTEM:
        raise SystemResourceReadOnlyException('系统声明的资源由代码维护，后台只读')


def _ensure_custom_permission(permission: Permission) -> None:
    if permission.permission_type is SourceTypeEnum.SYSTEM:
        raise SystemPermissionReadOnlyException('系统声明的权限由代码维护，后台只读')


class ResourceApplicationService:
    """资源 + 权限目录（**Resource 聚合**）：代码声明注册 / 对账 / 后台补充 / 目录读取。

    permission 是聚合内实体（身份从属于资源）——一律 load 聚合 → 实体方法变更 → update 整体落库。
    SYSTEM 条目由代码声明拥有、后台只读；CUSTOM 条目可由后台增删改。
    """

    def __init__(self, in_transaction: InTransactionType,
                 resource_repo: ResourceRepository,
                 role_repo: RoleRepository,
                 audit_service: AuditService,
                 audit_log_writer: AuditLogWriterPort,
                 permission_users_query: UsersAffectedByPermissionChangeQuery,
                 event_bus: EventBus) -> None:
        self.in_transaction = in_transaction
        self.resource_repo = resource_repo
        self.role_repo = role_repo
        self.audit_service = audit_service
        self.audit_log_writer = audit_log_writer
        self.permission_users_query = permission_users_query
        self.event_bus = event_bus

    # ---------------- 代码声明（幂等注册 + 对账） ----------------
    async def register_resource(self, data: RegisterResourceIn, operator_id: UserId) -> Resource:
        async with self.in_transaction():
            return await self._register_resource(data, operator_id)

    async def register_resources(self, module: str, declarations: list[RegisterResourceIn],
                                 operator_id: UserId) -> None:
        """批量注册，单事务原子；随后对账：本模块中已无代码声明的 SYSTEM 条目软删。

        软删而非硬删：保留 id 与角色引用，声明重新出现时 `declare_permission` 复活同一行、
        角色授权自动恢复。CUSTOM 条目一律不碰。
        """
        if {d.module for d in declarations} - {module}:
            raise ValueError(f'声明模块必须全部为 {module!r}')

        stale_permission_ids: list[set[PermissionId]] = []
        async with self.in_transaction():
            for data in declarations:
                await self._register_resource(data, operator_id)
            stale_permission_ids = await self._reconcile(module, declarations, operator_id)

        for ids in stale_permission_ids:
            await self._publish(ids)

    # ---------------- 后台补充：资源 ----------------
    @requires_permission('iam:resource:admin_create')
    async def create_resource(self, data: CreateResourceIn, current_user: CurrentUser,
                              request_meta: RequestMeta | None = None) -> ResourceOut:
        async with self.in_transaction():
            # 软删仍占位（唯一键仍在）→ 冲突判定显式含已删
            if await self.resource_repo.get_by_module_and_code(
                    data.module, data.code, include_deleted=True):
                raise ResourceCodeConflictException(f'资源已存在：{data.module}:{data.code}')
            resource = await self.resource_repo.create(Resource(
                id=ResourceId.new(),
                module=data.module,
                code=data.code,
                name=data.name,
                description=data.description,
                status=data.status,
                resource_type=SourceTypeEnum.CUSTOM,
                created_at=datetime.now(UTC),
                created_by=current_user.user_id,
            ))
            await self.audit_log_writer.write(
                current_user=current_user,
                request_meta=request_meta,
                resource='resource',
                action='create',
                summary=f'创建资源 {resource.name}',
                target_type='resource',
                target_id=str(resource.id.value),
                target_name=resource.name,
                detail={'key': resource.full_code(), 'module': resource.module},
            )
        return _resource_out(resource, await self.audit_service.build(resource))

    @requires_permission('iam:resource:admin_update')
    async def update_resource(self, data: UpdateResourceIn, current_user: CurrentUser,
                              request_meta: RequestMeta | None = None) -> None:
        status_changed = False
        async with self.in_transaction():
            resource = await self._load(data.id)
            _ensure_custom_resource(resource)
            before = self._resource_snapshot(resource)
            resource.change(data.name, data.description, current_user.user_id)
            if data.status != resource.status:
                resource.change_status(data.status, current_user.user_id)
                status_changed = True
            await self.resource_repo.update(resource)
            after = self._resource_snapshot(resource)
            await self.audit_log_writer.write(
                current_user=current_user,
                request_meta=request_meta,
                resource='resource',
                action='update',
                summary=f'更新资源 {resource.name}',
                target_type='resource',
                target_id=str(resource.id.value),
                target_name=resource.name,
                detail={
                    'before': before,
                    'after': after,
                    'changed': [f for f in before if before[f] != after[f]],
                },
            )
        if status_changed:
            await self._publish(p.id for p in resource.permissions)

    @requires_permission('iam:resource:admin_update')
    async def set_resource_status(self, resource_id: ResourceId, status: StatusEnum,
                                  current_user: CurrentUser, request_meta: RequestMeta | None = None) -> None:
        async with self.in_transaction():
            resource = await self._load(resource_id)
            _ensure_custom_resource(resource)
            previous_status = resource.status
            resource.change_status(status, current_user.user_id)
            await self.resource_repo.update(resource)
            await self.audit_log_writer.write(
                current_user=current_user,
                request_meta=request_meta,
                resource='resource',
                action='change_status',
                summary=f'{"启用" if status is StatusEnum.ACTIVE else "停用"}资源 {resource.name}',
                target_type='resource',
                target_id=str(resource.id.value),
                target_name=resource.name,
                detail={'from': previous_status.value, 'to': status.value},
            )
        await self._publish(p.id for p in resource.permissions)

    @requires_permission('iam:resource:admin_delete')
    async def delete_resources(self, resource_ids: list[ResourceId], current_user: CurrentUser,
                               request_meta: RequestMeta | None = None) -> None:
        """批量软删（单条传 [id]）：批量加载 → 校验 SYSTEM → 逐对象 apply → 1 条聚合审计。"""
        ids = list({r.value: r for r in resource_ids}.values())
        failed_id: ResourceId | None = None
        try:
            async with self.in_transaction():
                resources = await self._load_resources(ids, include_deleted=False)
                for resource in resources:
                    _ensure_custom_resource(resource)
                for resource in resources:
                    failed_id = resource.id
                    resource.delete(current_user.user_id)  # 级联软删聚合内仍存活的权限
                    await self.resource_repo.update(resource)
                await self._audit_batch_resources(resources, 'delete', current_user, request_meta)
        except BusinessBaseException as exc:
            # 单条软删失败不审计；批量软删失败是批量治理动作，留痕
            if len(ids) > 1:
                await self._write_batch_failure_audit(
                    'delete', ids, 'resource', '删除资源',
                    current_user, request_meta, exc, failed_id)
            raise
        await self._publish(p.id for resource in resources for p in resource.permissions)

    @requires_permission('iam:resource:admin_restore')
    async def restore_resources(self, resource_ids: list[ResourceId], current_user: CurrentUser,
                                request_meta: RequestMeta | None = None) -> None:
        """批量恢复（单条传 [id]）：只复活**随资源一起被删**的权限，1 条聚合审计。"""
        ids = list({r.value: r for r in resource_ids}.values())
        async with self.in_transaction():
            resources = await self._load_resources(
                ids, include_deleted=True, include_deleted_permissions=True)
            for resource in resources:
                if not resource.is_deleted:
                    raise ResourceNotDeletedException(
                        f'资源未被删除，无需恢复：{resource.name}')
                _ensure_custom_resource(resource)
            restored_permission_ids: list[PermissionId] = []
            for resource in resources:
                restored_permission_ids.extend(
                    self._restore_resource(resource, current_user.user_id))
                await self.resource_repo.update(resource)
            await self._audit_batch_resources(
                resources, 'restore', current_user, request_meta,
                restored_permission_ids=restored_permission_ids)
        await self._publish(restored_permission_ids)

    @requires_permission('iam:resource:admin_hard_delete')
    async def hard_delete_resources(self, resource_ids: list[ResourceId], current_user: CurrentUser,
                                    request_meta: RequestMeta | None = None) -> None:
        """批量彻底删除（单条传 [id]）：逐对象完整快照 + 审计；失败写 1 条批次记录。"""
        ids = list({r.value: r for r in resource_ids}.values())
        failed_id: ResourceId | None = None
        try:
            async with self.in_transaction():
                resources = await self._load_resources(
                    ids, include_deleted=True, include_deleted_permissions=True)
                for resource in resources:
                    if not resource.is_deleted:
                        raise ResourceNotDeletedException(
                            f'只能彻底删除已删除的资源：{resource.name}')
                permission_ids = [p.id for resource in resources for p in resource.permissions]
                # 引用行即将随权限删除，事后再查不到持有者 → 事务内预取
                affected_user_ids = frozenset(
                    await self.permission_users_query.resolve(permission_ids))
                await self.role_repo.remove_permissions(permission_ids)
                for resource in resources:
                    failed_id = resource.id
                    snapshot = ResourceHardDeleteSnapshot.from_resource(resource)
                    await self.resource_repo.hard_delete(resource.id)
                    await self.audit_log_writer.write(
                        current_user=current_user,
                        request_meta=request_meta,
                        resource='resource',
                        action='hard_delete',
                        summary=f'彻底删除资源 {resource.name}',
                        target_type='resource',
                        target_id=str(resource.id.value),
                        target_name=resource.name,
                        detail=snapshot.model_dump(mode='json'),
                    )
        except BusinessBaseException as exc:
            await self._write_batch_failure_audit(
                'hard_delete', ids, 'resource', '彻底删除资源',
                current_user, request_meta, exc, failed_id)
            raise
        await self._publish(permission_ids, affected_user_ids=affected_user_ids)

    # ---------------- 后台补充：权限 ----------------
    @requires_permission('iam:permission:admin_create')
    async def create_permission(self, data: CreatePermissionIn,
                                current_user: CurrentUser, request_meta: RequestMeta | None = None) -> PermissionOut:
        async with self.in_transaction():
            # 全量装配：已删的 action 仍占身份，需给出冲突而非撞唯一键
            resource = await self._load(data.resource_id, include_deleted_permissions=True)
            if resource.get_permission(data.action) is not None:
                raise PermissionActionConflictException(
                    f'权限已存在：{resource.full_code()}:{data.action}')
            permission = resource.declare_permission(
                data.action, data.name, data.description, SourceTypeEnum.CUSTOM,
                current_user.user_id, status=data.status, surface=data.surface)
            await self.resource_repo.update(resource)
            await self.audit_log_writer.write(
                current_user=current_user,
                request_meta=request_meta,
                resource='resource',
                action='create_permission',
                summary=f'创建权限 {permission.name}',
                target_type='permission',
                target_id=str(permission.id.value),
                target_name=permission.name,
                detail={
                    'resource_id': str(resource.id.value),
                    'resource_key': resource.full_code(),
                    'action': permission.action,
                    'status': permission.status.value,
                    'surface': permission.surface.value if permission.surface else None,
                },
            )
        return _permission_out(
            resource, permission, await self.audit_service.build(permission))

    @requires_permission('iam:permission:admin_update')
    async def update_permission(self, data: UpdatePermissionIn, current_user: CurrentUser,
                                request_meta: RequestMeta | None = None) -> None:
        status_changed = False
        async with self.in_transaction():
            resource, permission = await self._load_permission(data.id)
            _ensure_custom_permission(permission)
            before = self._permission_snapshot(permission)
            permission.change(data.name, data.description, current_user.user_id)
            if 'surface' in data.model_fields_set:
                permission.change_surface(data.surface, current_user.user_id)
            if data.status != permission.status:
                permission.change_status(data.status, current_user.user_id)
                status_changed = True
            await self.resource_repo.update(resource)
            after = self._permission_snapshot(permission)
            await self.audit_log_writer.write(
                current_user=current_user,
                request_meta=request_meta,
                resource='resource',
                action='update_permission',
                summary=f'更新权限 {permission.name}',
                target_type='permission',
                target_id=str(permission.id.value),
                target_name=permission.name,
                detail={
                    'resource_id': str(resource.id.value),
                    'resource_key': resource.full_code(),
                    'before': before,
                    'after': after,
                    'changed': [f for f in before if before[f] != after[f]],
                },
            )
        if status_changed:
            await self._publish([permission.id])

    @requires_permission('iam:permission:admin_update')
    async def set_permission_status(self, permission_id: PermissionId, status: StatusEnum,
                                    current_user: CurrentUser, request_meta: RequestMeta | None = None) -> None:
        async with self.in_transaction():
            resource, permission = await self._load_permission(permission_id)
            _ensure_custom_permission(permission)
            previous_status = permission.status
            permission.change_status(status, current_user.user_id)
            await self.resource_repo.update(resource)
            await self.audit_log_writer.write(
                current_user=current_user,
                request_meta=request_meta,
                resource='resource',
                action='change_permission_status',
                summary=f'{"启用" if status is StatusEnum.ACTIVE else "停用"}权限 {permission.name}',
                target_type='permission',
                target_id=str(permission.id.value),
                target_name=permission.name,
                detail={
                    'resource_id': str(resource.id.value),
                    'resource_key': resource.full_code(),
                    'from': previous_status.value,
                    'to': status.value,
                },
            )
        await self._publish([permission_id])

    @requires_permission('iam:permission:admin_delete')
    async def delete_permission(self, permission_id: PermissionId,
                                current_user: CurrentUser, request_meta: RequestMeta | None = None) -> None:
        async with self.in_transaction():
            resource, permission = await self._load_permission(permission_id)
            _ensure_custom_permission(permission)
            previous_status = permission.status
            permission.delete(current_user.user_id)
            await self.resource_repo.update(resource)
            await self.audit_log_writer.write(
                current_user=current_user,
                request_meta=request_meta,
                resource='resource',
                action='delete_permission',
                summary=f'删除权限 {permission.name}',
                target_type='permission',
                target_id=str(permission.id.value),
                target_name=permission.name,
                detail={
                    'resource_id': str(resource.id.value),
                    'resource_key': resource.full_code(),
                    'action': permission.action,
                    'previous_status': previous_status.value,
                },
            )
        await self._publish([permission_id])

    @requires_permission('iam:permission:admin_restore')
    async def restore_permissions(self, permission_ids: list[PermissionId], current_user: CurrentUser,
                                  request_meta: RequestMeta | None = None) -> None:
        """批量恢复（单条传 [id]）：只允许父资源仍存活的已删权限；1 条聚合审计。"""
        ids = list({p.value: p for p in permission_ids}.values())
        async with self.in_transaction():
            pairs = await self._load_permission_pairs(ids, require_resource_alive=True)
            self._ensure_permissions_deleted(pairs, '权限未被删除，无需恢复')
            for _, permission in pairs:
                _ensure_custom_permission(permission)
            for _, permission in pairs:
                permission.restore(current_user.user_id)
            await self._update_resource_aggregates(pairs)
            await self._audit_batch_permissions(pairs, 'restore', current_user, request_meta)
        await self._publish(ids)

    @requires_permission('iam:permission:admin_hard_delete')
    async def hard_delete_permissions(self, permission_ids: list[PermissionId],
                                      current_user: CurrentUser,
                                      request_meta: RequestMeta | None = None) -> None:
        """批量彻底删除（单条传 [id]）：逐对象完整快照 + 审计；失败写 1 条批次记录。"""
        ids = list({p.value: p for p in permission_ids}.values())
        failed_id: PermissionId | None = None
        try:
            async with self.in_transaction():
                pairs = await self._load_permission_pairs(ids, require_resource_alive=True)
                self._ensure_permissions_deleted(pairs, '只能彻底删除已删除的权限')
                affected_user_ids = frozenset(
                    await self.permission_users_query.resolve(ids))
                await self.role_repo.remove_permissions(ids)
                for resource, permission in pairs:
                    failed_id = permission.id
                    snapshot = PermissionHardDeleteSnapshot.from_permission(resource, permission)
                    await self.resource_repo.hard_delete_permission(permission.id)
                    await self.audit_log_writer.write(
                        current_user=current_user,
                        request_meta=request_meta,
                        resource='resource',
                        action='hard_delete_permission',
                        summary=f'彻底删除权限 {permission.name}',
                        target_type='permission',
                        target_id=str(permission.id.value),
                        target_name=permission.name,
                        detail=snapshot.model_dump(mode='json'),
                    )
        except BusinessBaseException as exc:
            await self._write_batch_failure_audit(
                'hard_delete_permission', ids, 'permission', '彻底删除权限',
                current_user, request_meta, exc, failed_id)
            raise
        await self._publish(ids, affected_user_ids=affected_user_ids)

    # ---------------- 读取 ----------------
    @requires_permission(('iam:resource:admin_read', 'iam:permission:admin_read'), 'iam:role:admin_read')
    async def get_catalog(self, current_user: CurrentUser) -> CatalogOut:
        """返回「模块 → 资源 → 权限」三级结构（装配聚合 + 内存分组，无 N+1）。

        只排除**已删**；**停用的照列**（停用 ≠ 删除，管理时要看得到才能启用）。
        """
        modules: dict[str, CatalogModuleOut] = {}
        # 缺省即：资源、聚合内权限都只装配未删的
        for resource in await self.resource_repo.get_all():
            permissions = resource.permissions
            module_out = modules.setdefault(resource.module, CatalogModuleOut(module=resource.module))
            module_out.resources.append(CatalogResourceOut(
                id=resource.id,
                module=resource.module,
                code=resource.code,
                key=resource.full_code(),
                name=resource.name,
                description=resource.description,
                status=resource.status,
                permissions=[CatalogPermissionOut(
                    id=p.id,
                    action=p.action,
                    key=p.full_code(resource),
                    name=p.name,
                    description=p.description,
                    status=p.status,
                    surface=p.surface,
                ) for p in permissions],
            ))
        return CatalogOut(modules=list(modules.values()))

    @requires_permission('iam:resource:admin_read', 'iam:permission:admin_read')
    async def get_resources(self, current_user: CurrentUser,
                            status: StatusEnum | None = None,
                            deleted: bool = False,
                            include_deleted_permissions: bool = False) -> list[ResourceOut]:
        """扁平资源列表（含聚合内权限 + 审计）；`deleted` = 回收站。"""
        resources = await self.resource_repo.get_all(
            status, deleted, include_deleted_permissions=include_deleted_permissions)
        resource_audits = await self.audit_service.build_many(resources)
        permissions = [p for resource in resources for p in resource.permissions]
        permission_audits = iter(await self.audit_service.build_many(permissions))

        items: list[ResourceOut] = []
        for resource, audit in zip(resources, resource_audits, strict=True):
            items.append(_resource_out(resource, audit, (
                _permission_out(resource, p, next(permission_audits))
                for p in resource.permissions
            )))
        return items

    @requires_permission('iam:permission:admin_read', 'iam:resource:admin_read')
    async def get_permissions(self, current_user: CurrentUser,
                              deleted: bool = False) -> list[PermissionListItemOut]:
        """扁平权限列表（含所属资源 + 审计）。

        `deleted=True` = 权限回收站：只列**资源仍存活**的已删权限。
        随资源一起被删的权限不单独出现，跟着资源恢复/彻底删除。
        """
        resources = await self.resource_repo.get_all(
            deleted=False, include_deleted_permissions=deleted)
        rows = [(resource, permission)
                for resource in resources
                for permission in resource.permissions
                if permission.is_deleted == deleted]
        audits = await self.audit_service.build_many([p for _, p in rows])

        items: list[PermissionListItemOut] = []
        for (resource, permission), audit in zip(rows, audits, strict=True):
            out = _permission_out(resource, permission, audit)
            items.append(PermissionListItemOut(
                **out.model_dump(),
                resource_key=resource.full_code(),
                resource_name=resource.name,
            ))
        return items

    # ---------------- 内部方法 ----------------
    @staticmethod
    def _resource_snapshot(resource: Resource) -> dict:
        return {
            'name': resource.name,
            'description': resource.description,
            'status': resource.status.value,
        }

    @staticmethod
    def _permission_snapshot(permission: Permission) -> dict:
        return {
            'name': permission.name,
            'description': permission.description,
            'status': permission.status.value,
            'surface': permission.surface.value if permission.surface else None,
        }

    async def _publish(self, permission_ids: Iterable[PermissionId], *,
                       affected_user_ids: frozenset[UserId] | None = None) -> None:
        ids = frozenset(permission_ids)
        if not ids and affected_user_ids is None:
            return
        await self.event_bus.publish(ResourceChanged(
            id=EventId.new(), permission_ids=ids, affected_user_ids=affected_user_ids))

    async def _audit_batch_resources(
            self, resources: list[Resource], action: str, current_user: CurrentUser,
            request_meta: RequestMeta | None, *,
            restored_permission_ids: Iterable[PermissionId] = ()) -> None:
        """资源软删 / 恢复：单条也走聚合审计，批量 1 条。"""
        single = len(resources) == 1
        label = '删除' if action == 'delete' else '恢复'
        detail: dict = {
            'resource_ids': [str(resource.id.value) for resource in resources],
            'count': len(resources),
        }
        if action == 'delete':
            detail['permission_ids'] = sorted(
                str(p.id.value) for resource in resources for p in resource.permissions)
        else:
            detail['restored_permission_ids'] = sorted(
                str(p.value) for p in restored_permission_ids)
        await self.audit_log_writer.write(
            current_user=current_user,
            request_meta=request_meta,
            resource='resource',
            action=action,
            summary=(f'{label}资源 {resources[0].name}' if single
                     else f'批量{label}资源 {len(resources)} 个'),
            target_type='resource',
            target_id=str(resources[0].id.value) if single else None,
            target_name=resources[0].name if single else None,
            detail=detail,
        )

    async def _audit_batch_permissions(
            self, pairs: list[tuple[Resource, Permission]], action: str,
            current_user: CurrentUser, request_meta: RequestMeta | None) -> None:
        """权限恢复：单条也走聚合审计，批量 1 条。"""
        single = len(pairs) == 1
        label = '恢复' if action == 'restore' else '删除'
        _, permission = pairs[0]
        await self.audit_log_writer.write(
            current_user=current_user,
            request_meta=request_meta,
            resource='resource',
            action=action,
            summary=(f'{label}权限 {permission.name}' if single
                     else f'批量{label}权限 {len(pairs)} 个'),
            target_type='permission',
            target_id=str(permission.id.value) if single else None,
            target_name=permission.name if single else None,
            detail={
                'permission_ids': [str(p.id.value) for _, p in pairs],
                'resource_ids': sorted({str(r.id.value) for r, _ in pairs}),
                'count': len(pairs),
            },
        )

    async def _write_batch_failure_audit(
            self, action: str, ids: list[ResourceId] | list[PermissionId],
            target_type: str, label: str, current_user: CurrentUser,
            request_meta: RequestMeta | None, exc: BusinessBaseException,
            failed_id: ResourceId | PermissionId | None) -> None:
        """批量软删 / 彻底删除失败：rollback 后另开事务写 1 条批次记录。"""
        single = len(ids) == 1
        try:
            async with self.in_transaction():
                await self.audit_log_writer.write(
                    current_user=current_user,
                    request_meta=request_meta,
                    resource='resource',
                    action=action,
                    summary=(f'{label}失败' if single
                             else f'批量{label}失败（请求 {len(ids)} 个）'),
                    target_type=target_type,
                    target_id=str(ids[0].value) if single else None,
                    detail={
                        'requested_ids': [str(entity_id.value) for entity_id in ids],
                        'count': len(ids),
                        'failed_id': str(failed_id.value) if failed_id else None,
                    },
                    success=False,
                    error_code=exc.code,
                    error_message=str(exc),
                )
        except Exception:
            logger.opt(exception=True).warning('批量资源操作失败审计写入失败')

    async def _reconcile(self, module: str, declarations: list[RegisterResourceIn],
                         operator_id: UserId) -> list[set[PermissionId]]:
        """对账：本模块中不再被代码声明的 SYSTEM 资源/权限 → 软删。假定事务已开。

        返回每次变更受影响的权限 id 集（供调用方在提交后发快照失效事件）。
        """
        declared = {(d.module, d.code): {p.action for p in d.permissions}
                    for d in declarations}
        stale_groups: list[set[PermissionId]] = []
        resources = await self.resource_repo.get_by_module(
            module, include_deleted=True, include_deleted_permissions=True)

        for resource in resources:
            if resource.resource_type is not SourceTypeEnum.SYSTEM:
                continue

            key = (resource.module, resource.code)
            if key not in declared:
                if not resource.is_deleted:
                    resource.delete(operator_id)
                    await self.resource_repo.update(resource)
                    logger.warning('对账：SYSTEM 资源已无代码声明，软删 {!r}', resource.full_code())
                    stale_groups.append({p.id for p in resource.permissions})
                continue

            actions = declared[key]
            stale = [p for p in resource.permissions
                     if p.permission_type is SourceTypeEnum.SYSTEM
                     and p.action not in actions and not p.is_deleted]
            if not stale:
                continue
            for permission in stale:
                permission.delete(operator_id)
                logger.warning('对账：SYSTEM 权限已无代码声明，软删 {!r}',
                               permission.full_code(resource))
            await self.resource_repo.update(resource)
            stale_groups.append({p.id for p in stale})

        return stale_groups

    async def _load(self, resource_id: ResourceId, *,
                    include_deleted_permissions: bool = False) -> Resource:
        """写侧加载：仓储默认不返回已删资源/权限。"""
        resource = await self.resource_repo.get(
            resource_id, include_deleted_permissions=include_deleted_permissions)
        if resource is None:
            raise ResourceNotFoundException(f'资源不存在：{resource_id}')
        return resource

    async def _load_resources(self, ids: list[ResourceId], *, include_deleted: bool,
                              include_deleted_permissions: bool = False) -> list[Resource]:
        """批量加载聚合；任一 id 不存在即整体拒绝（all-or-nothing）。"""
        resources = await self.resource_repo.get_by_ids(
            ids, include_deleted=include_deleted,
            include_deleted_permissions=include_deleted_permissions)
        by_id = {resource.id.value: resource for resource in resources}
        missing = [resource_id for resource_id in ids if resource_id.value not in by_id]
        if missing:
            joined = ', '.join(str(resource_id.value) for resource_id in missing)
            raise ResourceNotFoundException(f'资源不存在：{joined}')
        return [by_id[resource_id.value] for resource_id in ids]

    async def _load_permission_pairs(
            self, ids: list[PermissionId], *, require_resource_alive: bool) -> list[tuple[Resource, Permission]]:
        """按权限 id 批量加载 (父资源, 权限)；父资源已删时按业务拒绝（权限只能随资源处理）。"""
        resources = await self.resource_repo.get_by_permission_ids(ids, include_deleted=True)
        by_permission: dict[PermissionId, tuple[Resource, Permission]] = {}
        for resource in resources:
            for permission in resource.permissions:
                by_permission[permission.id] = (resource, permission)

        missing = [permission_id for permission_id in ids if permission_id not in by_permission]
        if missing:
            joined = ', '.join(str(permission_id.value) for permission_id in missing)
            raise PermissionNotFoundException(f'权限不存在：{joined}')

        pairs = [by_permission[permission_id] for permission_id in ids]
        if require_resource_alive:
            for resource, permission in pairs:
                if resource.is_deleted:
                    raise PermissionResourceDeletedException(
                        f'所属资源已删除，权限只能随资源恢复 / 彻底删除：{permission.name}')
        return pairs

    @staticmethod
    def _ensure_permissions_deleted(pairs: list[tuple[Resource, Permission]], label: str) -> None:
        for _, permission in pairs:
            if not permission.is_deleted:
                raise PermissionNotDeletedException(f'{label}：{permission.name}')

    @staticmethod
    def _restore_resource(resource: Resource, operator_id: UserId) -> list[PermissionId]:
        """恢复资源，只复活**随资源一起被删**的权限（删除时间早于资源的保持已删）。"""
        deleted_at = resource.deleted_at
        resource.restore(operator_id)
        restored: list[PermissionId] = []
        for permission in resource.permissions:
            if (permission.is_deleted and permission.deleted_at is not None
                    and deleted_at is not None and permission.deleted_at >= deleted_at):
                permission.restore(operator_id)
                restored.append(permission.id)
        return restored

    async def _update_resource_aggregates(
            self, pairs: list[tuple[Resource, Permission]]) -> None:
        """同一聚合只落库一次（多条权限可能属于同一资源）。"""
        updated: set[ResourceId] = set()
        for resource, _ in pairs:
            if resource.id in updated:
                continue
            updated.add(resource.id)
            await self.resource_repo.update(resource)

    async def _load_permission(self, permission_id: PermissionId, *,
                               include_deleted: bool = False) -> tuple[Resource, Permission]:
        # include_deleted=True 时连带装配已删权限（回收站恢复 / 彻底删除）
        resource = await self.resource_repo.get_by_permission_id(
            permission_id, include_deleted=include_deleted)
        permission = resource.get_permission_by_id(permission_id) if resource else None
        if resource is None or permission is None:
            raise PermissionNotFoundException(f'权限不存在：{permission_id}')
        return resource, permission

    async def _register_resource(self, data: RegisterResourceIn, operator_id: UserId) -> Resource:
        """幂等 upsert：按自然键查 → 建或改。假定事务已开。"""
        # 声明是写路径：已删资源要复活、已删权限要按 action 复活，故全量装配
        resource = await self.resource_repo.get_by_module_and_code(
            data.module, data.code, include_deleted=True, include_deleted_permissions=True)
        if resource is None:
            resource = Resource(
                id=ResourceId.new(),
                module=data.module,
                code=data.code,
                name=data.name,
                description=data.description,
                status=StatusEnum.ACTIVE,
                resource_type=SourceTypeEnum.SYSTEM,
                created_at=datetime.now(UTC),
                created_by=operator_id,
            )
            for p in data.permissions:
                resource.declare_permission(
                    p.action, p.name, p.description, SourceTypeEnum.SYSTEM, operator_id,
                    surface=p.surface)
            return await self.resource_repo.create(resource)

        if resource.is_deleted:  # 代码重新声明 = 幂等复活
            resource.restore(operator_id)
        if resource.name != data.name or resource.description != data.description:
            resource.change(data.name, data.description, operator_id)
        if resource.status is not StatusEnum.ACTIVE:
            resource.change_status(StatusEnum.ACTIVE, operator_id)
        for p in data.permissions:
            resource.declare_permission(
                p.action, p.name, p.description, SourceTypeEnum.SYSTEM, operator_id,
                surface=p.surface)
        await self.resource_repo.update(resource)
        return resource
