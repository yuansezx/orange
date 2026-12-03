from datetime import datetime, UTC

from loguru import logger

from app.core.application.dto import RequestMeta
from app.core.domain.event_bus import EventBus
from app.core.domain.units_of_work import InTransactionType
from app.core.domain.value_objects import EventId
from app.core.exceptions import BusinessBaseException
from app.core.utils.schemas import PageResult
from app.iam.application.common.decorators import requires_permission
from app.iam.application.common.exceptions import PermissionDeniedException
from app.iam.application.common.ports import AuditLogWriterPort
from app.iam.application.common.queries import PermissionExistsQuery
from app.iam.application.common.services import AuditService, DeptRefService
from app.iam.application.dept.exceptions import DeptNotFoundException
from app.iam.application.resource.exceptions import PermissionNotFoundException
from app.iam.application.role.dto import (
    CreateRoleIn,
    GetRolesIn,
    RoleDetailOut,
    RoleHardDeleteSnapshot,
    RoleListItemOut,
    RoleOut,
    UpdateRoleIn,
)
from app.iam.application.role.exceptions import RoleCodeConflictException, RoleNotFoundException
from app.iam.domain.current_user.entities import CurrentUser
from app.iam.domain.dept.repositories import DeptRepository
from app.iam.domain.role.entities import Role
from app.iam.domain.role.events import RoleChanged
from app.iam.domain.role.exceptions import RoleNotDeletedException
from app.iam.domain.role.repositories import RoleRepository, SearchRole
from app.iam.domain.role.services import RoleAccessService
from app.iam.domain.shared.enums import StatusEnum
from app.iam.domain.shared.value_objects import DeptId, PermissionId, RoleId, UserId
from app.iam.domain.user_role_assignment.repositories import UserRoleRepository


def _to_out(role: Role) -> RoleOut:
    return RoleOut(
        id=role.id,
        code=role.code,
        name=role.name,
        data_scope=role.data_scope,
        status=role.status,
        description=role.description,
        permission_ids=list(role.permission_ids),
        dept_ids=list(role.custom_dept_ids),
        created_at=role.created_at,
        updated_at=role.updated_at,
        deleted_at=role.deleted_at,
    )


class RoleApplicationService:
    """角色用例：CRUD + 角色↔权限 / 角色↔部门 的整体设置。

    Role 是聚合根（持有权限/部门集合），故一律 load → 实体方法变更 → update。
    """

    def __init__(self, in_transaction: InTransactionType,
                 role_repo: RoleRepository,
                 permission_exists_query: PermissionExistsQuery,
                 dept_repo: DeptRepository,
                 role_access_service: RoleAccessService,
                 audit_service: AuditService,
                 audit_log_writer: AuditLogWriterPort,
                 dept_ref_service: DeptRefService,
                 user_role_repo: UserRoleRepository,
                 event_bus: EventBus) -> None:
        self.in_transaction = in_transaction
        self.role_repo = role_repo
        self.permission_exists_query = permission_exists_query
        self.dept_repo = dept_repo
        self.role_access_service = role_access_service
        self.user_role_repo = user_role_repo
        self.audit_service = audit_service
        self.audit_log_writer = audit_log_writer
        self.dept_ref_service = dept_ref_service
        self.event_bus = event_bus

    # ---------------- 写 ----------------
    @requires_permission('iam:role:admin_create')
    async def create_role(self, data: CreateRoleIn, current_user: CurrentUser,
                          request_meta: RequestMeta | None = None) -> Role:
        async with self.in_transaction():
            if await self.role_repo.get_by_code(data.code, include_deleted=True):
                raise RoleCodeConflictException(f'角色 code 已存在：{data.code}')
            permission_ids = set(data.permission_ids)
            dept_ids = set(data.dept_ids)
            if permission_ids:
                await self._ensure_permissions_exist(permission_ids)
            if dept_ids:
                await self._ensure_depts_exist(dept_ids)
            role = await self.role_repo.create(Role(
                id=RoleId.new(),
                code=data.code,
                name=data.name,
                data_scope=data.data_scope,
                status=data.status,
                description=data.description,
                permission_ids=permission_ids,
                custom_dept_ids=dept_ids,
                created_at=datetime.now(UTC),
                created_by=current_user.user_id,
            ))
            await self.audit_log_writer.write(
                current_user=current_user,
                request_meta=request_meta,
                resource='role',
                action='create',
                summary=f'创建角色 {role.name}',
                target_type='role',
                target_id=str(role.id.value),
                target_name=role.name,
                detail={
                    'code': role.code,
                    'data_scope': role.data_scope.value,
                    'permission_ids': sorted(str(p) for p in role.permission_ids),
                    'dept_ids': sorted(str(d) for d in role.custom_dept_ids),
                },
            )
            return role

    @requires_permission('iam:role:admin_update')
    async def update_role(self, data: UpdateRoleIn, current_user: CurrentUser,
                          request_meta: RequestMeta | None = None) -> None:
        """整体替换角色（PUT 语义）：属性 / 权限集 / 数据范围部门集一次提交，单事务原子。

        权限 id 先按「未删」过滤：权限被软删后角色仍持有其 id，前端权限树也看不到；
        若照原样提交会报「无效权限 id」。更新时忽略失效 id 并顺带清理悬空引用。
        """
        async with self.in_transaction():
            role = await self._load_accessible(data.id, current_user)
            before = self._role_snapshot(role)
            before_permissions = set(role.permission_ids)
            before_depts = set(role.custom_dept_ids)

            permission_ids = set(data.permission_ids)
            dept_ids = set(data.dept_ids)
            if permission_ids:
                permission_ids = await self.permission_exists_query.filter_existing(
                    list(permission_ids))
            if dept_ids:
                await self._ensure_depts_exist(dept_ids)
            role.change(data.name, data.data_scope, data.description, current_user.user_id)
            await self._change_status(role, data.status, current_user)
            role.set_permissions(permission_ids, current_user.user_id)
            role.set_depts(dept_ids, current_user.user_id)
            await self.role_repo.update(role)

            after = self._role_snapshot(role)
            changed = [field for field in before if before[field] != after[field]]
            if role.permission_ids != before_permissions:
                changed.append('permissions')
            if role.custom_dept_ids != before_depts:
                changed.append('depts')
            await self.audit_log_writer.write(
                current_user=current_user,
                request_meta=request_meta,
                resource='role',
                action='update',
                summary=f'更新角色 {role.name}',
                target_type='role',
                target_id=str(role.id.value),
                target_name=role.name,
                detail={
                    'before': before,
                    'after': after,
                    'changed': changed,
                    'permission_ids': sorted(str(p) for p in role.permission_ids),
                    'dept_ids': sorted(str(d) for d in role.custom_dept_ids),
                    'added_permissions': sorted(
                        str(p) for p in role.permission_ids - before_permissions),
                    'removed_permissions': sorted(
                        str(p) for p in before_permissions - role.permission_ids),
                    'added_depts': sorted(
                        str(d) for d in role.custom_dept_ids - before_depts),
                    'removed_depts': sorted(
                        str(d) for d in before_depts - role.custom_dept_ids),
                },
            )
        # 整体替换：名称/权限/数据范围变更都影响持有者快照（多清无害）
        await self.event_bus.publish(RoleChanged(id=EventId.new(), role_id=role.id))

    @requires_permission('iam:role:admin_update')
    async def set_role_status(self, role_id: RoleId, status: StatusEnum,
                              current_user: CurrentUser, request_meta: RequestMeta | None = None) -> None:
        """统一启用/停用入口——与整体更新共用加载/鉴权/状态变更逻辑。"""
        async with self.in_transaction():
            role = await self._load_accessible(role_id, current_user)
            previous_status = role.status
            await self._change_status(role, status, current_user)
            await self.role_repo.update(role)
            await self.audit_log_writer.write(
                current_user=current_user,
                request_meta=request_meta,
                resource='role',
                action='change_status',
                summary=f'{"启用" if status is StatusEnum.ACTIVE else "停用"}角色 {role.name}',
                target_type='role',
                target_id=str(role.id.value),
                target_name=role.name,
                detail={'from': previous_status.value, 'to': status.value},
            )
        await self.event_bus.publish(RoleChanged(id=EventId.new(), role_id=role_id))

    @requires_permission('iam:role:admin_delete')
    async def delete_roles(self, role_ids: list[RoleId], current_user: CurrentUser,
                           request_meta: RequestMeta | None = None) -> None:
        """批量软删（单条传 [id]）：批量加载 → 状态校验 → 逐对象 apply → 1 条聚合审计。"""
        ids = list({r.value: r for r in role_ids}.values())
        failed_id: RoleId | None = None
        try:
            async with self.in_transaction():
                roles = await self._load_roles(ids, include_deleted=False)
                for role in roles:
                    failed_id = role.id
                    await self._apply_delete_role(role, current_user)
                await self._audit_batch_roles(roles, 'delete', current_user, request_meta)
        except BusinessBaseException as exc:
            # 单条软删失败不审计；批量软删失败是批量治理动作，留痕
            if len(ids) > 1:
                await self._write_batch_failure_audit(
                    'delete', ids, current_user, request_meta, exc, failed_id)
            raise
        await self._publish_role_changes([(role_id, None) for role_id in ids])

    @requires_permission('iam:role:admin_restore')
    async def restore_roles(self, role_ids: list[RoleId], current_user: CurrentUser,
                            request_meta: RequestMeta | None = None) -> None:
        """批量恢复（单条传 [id]）：批量加载 → 状态校验 → 逐对象 apply → 1 条聚合审计。"""
        ids = list({r.value: r for r in role_ids}.values())
        async with self.in_transaction():
            roles = await self._load_roles(ids, include_deleted=True)
            self._ensure_restore_state(roles)
            for role in roles:
                await self._apply_restore_role(role, current_user)
            await self._audit_batch_roles(roles, 'restore', current_user, request_meta)
        await self._publish_role_changes([(role_id, None) for role_id in ids])

    @requires_permission('iam:role:admin_hard_delete')
    async def hard_delete_roles(self, role_ids: list[RoleId], current_user: CurrentUser,
                                request_meta: RequestMeta | None = None) -> None:
        """批量彻底删除（单条传 [id]）：逐对象完整快照 + 审计；失败写 1 条批次记录。"""
        ids = list({r.value: r for r in role_ids}.values())
        failed_id: RoleId | None = None
        changes: list[tuple[RoleId, frozenset[UserId]]] = []
        try:
            async with self.in_transaction():
                roles = await self._load_roles(ids, include_deleted=True)
                self._ensure_hard_delete_state(roles)
                for role in roles:
                    failed_id = role.id
                    # 分配行即将随角色删除，事后再查不到持有者 → 事务内预取
                    affected_user_ids = frozenset(
                        await self.user_role_repo.get_user_ids_by_role(role.id))
                    snapshot = RoleHardDeleteSnapshot.from_role(
                        role, affected_user_ids=list(affected_user_ids))
                    await self._apply_hard_delete_role(role)
                    await self.audit_log_writer.write(
                        current_user=current_user,
                        request_meta=request_meta,
                        resource='role',
                        action='hard_delete',
                        summary=f'彻底删除角色 {role.name}',
                        target_type='role',
                        target_id=str(role.id.value),
                        target_name=role.name,
                        detail=snapshot.model_dump(mode='json'),
                    )
                    changes.append((role.id, affected_user_ids))
        except BusinessBaseException as exc:
            await self._write_batch_failure_audit(
                'hard_delete', ids, current_user, request_meta, exc, failed_id)
            raise
        await self._publish_role_changes(changes)

    async def _load_roles(self, ids: list[RoleId], *, include_deleted: bool) -> list[Role]:
        """角色不受数据范围约束：`RoleAccessService.can_access` 等价于「未删」，
        无法用于恢复 / 硬删（已删角色会被 allowed 集合排除），故批量只做存在性 + 状态校验。"""
        roles = await self.role_repo.get_by_ids(ids, include_deleted=include_deleted)
        by_id = {role.id.value: role for role in roles}
        missing = [role_id for role_id in ids if role_id.value not in by_id]
        if missing:
            joined = ', '.join(str(role_id.value) for role_id in missing)
            raise RoleNotFoundException(f'角色不存在：{joined}')
        return [by_id[role_id.value] for role_id in ids]

    @staticmethod
    def _ensure_restore_state(roles: list[Role]) -> None:
        for role in roles:
            if not role.is_deleted:
                raise RoleNotDeletedException(f'角色未被删除，无需恢复：{role.name}')

    @staticmethod
    def _ensure_hard_delete_state(roles: list[Role]) -> None:
        for role in roles:
            if not role.is_deleted:
                raise RoleNotDeletedException(f'只能彻底删除已删除的角色：{role.name}')

    async def _apply_delete_role(self, role: Role, current_user: CurrentUser) -> None:
        role.delete(current_user.user_id)
        await self.role_repo.update(role)

    async def _apply_restore_role(self, role: Role, current_user: CurrentUser) -> None:
        role.restore(current_user.user_id)
        await self.role_repo.update(role)

    async def _apply_hard_delete_role(self, role: Role) -> None:
        await self.user_role_repo.hard_delete_by_role(role.id)
        await self.role_repo.hard_delete(role.id)

    async def _audit_batch_roles(self, roles: list[Role], action: str,
                                 current_user: CurrentUser,
                                 request_meta: RequestMeta | None) -> None:
        single = len(roles) == 1
        label = '删除' if action == 'delete' else '恢复'
        await self.audit_log_writer.write(
            current_user=current_user,
            request_meta=request_meta,
            resource='role',
            action=action,
            summary=(f'{label}角色 {roles[0].name}' if single
                     else f'批量{label}角色 {len(roles)} 个'),
            target_type='role',
            target_id=str(roles[0].id.value) if single else None,
            target_name=roles[0].name if single else None,
            detail={
                'role_ids': [str(role.id.value) for role in roles],
                'count': len(roles),
            },
        )

    async def _write_batch_failure_audit(
            self, action: str, ids: list[RoleId], current_user: CurrentUser,
            request_meta: RequestMeta | None, exc: BusinessBaseException,
            failed_id: RoleId | None) -> None:
        label = '删除' if action == 'delete' else '彻底删除'
        single = len(ids) == 1
        try:
            async with self.in_transaction():
                await self.audit_log_writer.write(
                    current_user=current_user,
                    request_meta=request_meta,
                    resource='role',
                    action=action,
                    summary=(f'{label}角色失败' if single
                             else f'批量{label}角色失败（请求 {len(ids)} 个）'),
                    target_type='role',
                    target_id=str(ids[0].value) if single else None,
                    detail={
                        'requested_ids': [str(role_id.value) for role_id in ids],
                        'count': len(ids),
                        'failed_id': str(failed_id.value) if failed_id else None,
                    },
                    success=False,
                    error_code=exc.code,
                    error_message=str(exc),
                )
        except Exception:
            logger.opt(exception=True).warning('批量角色操作失败审计写入失败')

    async def _publish_role_changes(
            self, changes: list[tuple[RoleId, frozenset[UserId] | None]]) -> None:
        for role_id, affected_user_ids in changes:
            await self.event_bus.publish(RoleChanged(
                id=EventId.new(), role_id=role_id,
                affected_user_ids=affected_user_ids))

    # ---------------- 读 ----------------
    @requires_permission('iam:role:admin_read')
    async def get_role(self, role_id: RoleId, current_user: CurrentUser) -> RoleOut:
        role = await self.role_repo.get(role_id, include_deleted=True)
        if role is None:  # 读不惧已删（回收站要能看）
            raise RoleNotFoundException(f'角色不存在：{role_id}')
        return _to_out(role)

    @requires_permission('iam:role:admin_read')
    async def get_roles(self, data: GetRolesIn,
                        current_user: CurrentUser) -> PageResult[RoleListItemOut]:
        page = await self.role_repo.search(
            SearchRole(**data.model_dump()), data.page_size, data.page)
        roles = page.data or []
        audits = await self.audit_service.build_many(roles)
        items: list[RoleListItemOut] = []
        for role, audit in zip(roles, audits):
            fields = {**_to_out(role).model_dump(), **audit.model_dump()}
            items.append(RoleListItemOut(**fields))
        return PageResult(page=page.page, page_size=page.page_size, total=page.total, data=items)

    @requires_permission('iam:role:admin_read')
    async def get_role_detail(self, role_id: RoleId, current_user: CurrentUser) -> RoleDetailOut:
        role = await self.role_repo.get(role_id, include_deleted=True)
        if role is None:  # 读不惧已删（回收站要能看）
            raise RoleNotFoundException(f'角色不存在：{role_id}')
        audit = await self.audit_service.build(role)
        dept_refs = await self.dept_ref_service.build(list(role.custom_dept_ids))
        fields = {**_to_out(role).model_dump(), **audit.model_dump()}
        return RoleDetailOut(**fields, dept_refs=dept_refs)

    # ---------------- 内部 ----------------
    @staticmethod
    def _role_snapshot(role: Role) -> dict:
        return {
            'name': role.name,
            'data_scope': role.data_scope.value,
            'status': role.status.value,
            'description': role.description,
        }

    async def _change_status(self, role: Role, status: StatusEnum,
                             current_user: CurrentUser) -> None:
        """状态变更的唯一应用层入口（整体更新 / 专用状态接口共用）。"""
        role.change_status(status, current_user.user_id)

    async def _load_any(self, role_id: RoleId) -> Role:
        """读侧加载：不惧已删（回收站恢复 / 彻底删除用）。"""
        role = await self.role_repo.get(role_id, include_deleted=True)
        if role is None:
            raise RoleNotFoundException(f'角色不存在：{role_id}')
        return role

    async def _load_accessible(self, role_id: RoleId, current_user: CurrentUser) -> Role:
        role = await self.role_repo.get(role_id)  # 仓储默认不返回已删
        if role is None:
            raise RoleNotFoundException(f'角色不存在：{role_id}')
        if not await self.role_access_service.can_access([role_id], current_user):
            raise PermissionDeniedException('无权访问该角色')
        return role

    async def _ensure_permissions_exist(self, permission_ids: set[PermissionId]) -> None:
        found = await self.permission_exists_query.filter_existing(list(permission_ids))
        if len(found) != len(permission_ids):
            raise PermissionNotFoundException('存在无效的权限 id')

    async def _ensure_depts_exist(self, dept_ids: set[DeptId]) -> None:
        found = await self.dept_repo.get_by_ids(list(dept_ids))
        if len(found) != len(dept_ids):
            raise DeptNotFoundException('存在无效的部门 id')
