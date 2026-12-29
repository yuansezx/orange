"""iam 模块的依赖装配（组合根）。

- HTTP 路由经 FastAPI `Depends` 调用这里的 `get_*`；
- bootstrap / python api 等非 HTTP 入口手动调用同一批 `get_*`。

注意：这里没有容器，每次 `get_*` 都会 new 出新实例（HTTP 侧由 Depends 的
per-request 缓存兜住）。所以被装配的实现应是**无状态**的。

方言实现经 `persistence.module_infra(模块, 子模块)` 取：方言由模块的连接决定，
组合根**不硬编码方言**（返回的是模块，属性即实现类）。

缓存实现按 provider 选（provider 取连接声明的 `provider`，缺省等于连接的 `backend`），
与对象存储的 provider 注册表同款；未知 provider 直接报错。
"""
from typing import Any

from app.core import get_event_bus
from app.core.domain.units_of_work import InTransactionType
from app.core.infrastructure import cache, object_storage, persistence
from app.iam.application.api_key.services import (
    ApiKeyApplicationService,
    ApiKeyAuthenticationService,
)
from app.iam.application.authentication.services import AuthenticationApplicationService
from app.iam.application.common.ports import AuditLogWriterPort
from app.iam.application.common.queries import (
    EffectivePermissionQuery,
    PermissionExistsQuery,
    UsersAffectedByDeptChangeQuery,
    UsersAffectedByPermissionChangeQuery,
)
from app.iam.application.common.services import (
    AuditService,
    CurrentUserSnapshotService,
    DeptRefService,
)
from app.iam.application.current_user.ports import SessionManagerPort
from app.iam.application.current_user.services import CurrentUserApplicationService
from app.iam.application.dept.services import DeptApplicationService
from app.iam.application.preference.services import UserPreferenceApplicationService
from app.iam.application.resource.services import ResourceApplicationService
from app.iam.application.role.services import RoleApplicationService
from app.iam.application.user.ports import AvatarStoragePort
from app.iam.application.user.services import UserApplicationService
from app.iam.application.user_role_assignment.services import UserRoleApplicationService
from app.iam.domain.api_key.repositories import ApiKeyRepository
from app.iam.domain.current_user.repositories import CurrentUserRepository
from app.iam.domain.dept.repositories import DeptRepository
from app.iam.domain.dept.services import DeptAccessService
from app.iam.domain.preference.repositories import UserPreferenceRepository
from app.iam.domain.resource.repositories import ResourceRepository
from app.iam.domain.role.repositories import RoleRepository
from app.iam.domain.shared.services import DataScopeService
from app.iam.domain.user.repositories import UserRepository
from app.iam.domain.user.services import UserAccessService
from app.iam.domain.user_role_assignment.repositories import UserRoleRepository
from app.iam.domain.user_role_assignment.services import UserRoleAssignmentService
from app.iam.infrastructure.adapters.audit_log_writer_adapter import AuditLogWriterAdapter
from app.iam.infrastructure.adapters.avatar_storage_adapter import (
    AvatarStorageS3Adapter,
    AvatarStorageS3RustFSAdapter,
)
from app.iam.infrastructure.adapters.session_manager_adapter import SessionManagerJWTRedisAdapter
from app.iam.infrastructure.cache.api_key_repo import ApiKeyRepositoryWithRedisCacheImpl
from app.iam.infrastructure.cache.current_user_repo import CurrentUserRepositoryRedisImpl
from app.iam.infrastructure.settings import IAM_SETTINGS

# 按当前连接的方言解析 iam 的基础设施实现（models / repositories / queries）
_repos = persistence.module_infra('iam', 'repositories')
_queries = persistence.module_infra('iam', 'queries')


def get_in_transaction() -> InTransactionType:
    return persistence.get_in_transaction('iam')


def get_user_repo() -> UserRepository:
    return _repos.UserRepositoryTortoiseImpl()


def get_api_key_repo() -> ApiKeyRepository:
    return ApiKeyRepositoryWithRedisCacheImpl(
        inner=_repos.ApiKeyRepositoryTortoiseImpl(),
        redis_conn=get_cache_client(),
    )


def get_dept_repo() -> DeptRepository:
    return _repos.DeptRepositoryTortoiseImpl()


def get_preference_repo() -> UserPreferenceRepository:
    return _repos.UserPreferenceRepositoryTortoiseImpl()


def get_preference_app_service() -> UserPreferenceApplicationService:
    return UserPreferenceApplicationService(
        preference_repo=get_preference_repo(),
        in_transaction=get_in_transaction(),
    )


def get_resource_repo() -> ResourceRepository:
    return _repos.ResourceRepositoryTortoiseImpl()


def get_user_access_service() -> UserAccessService:
    return UserAccessService(get_user_repo())


def get_dept_access_service() -> DeptAccessService:
    return DeptAccessService(get_dept_repo())


def get_data_scope_service() -> DataScopeService:
    return DataScopeService(
        user_role_repo=get_user_role_repo(),
        role_repo=get_role_repo(),
        dept_repo=get_dept_repo(),
    )


def get_audit_service() -> AuditService:
    return AuditService(get_user_repo())


def get_audit_log_writer() -> AuditLogWriterPort:
    return AuditLogWriterAdapter()


def get_dept_ref_service() -> DeptRefService:
    return DeptRefService(get_dept_repo())


def get_dept_app_service() -> DeptApplicationService:
    return DeptApplicationService(
        in_transaction=get_in_transaction(),
        dept_repo=get_dept_repo(),
        user_repo=get_user_repo(),
        dept_access_service=get_dept_access_service(),
        audit_service=get_audit_service(),
        audit_log_writer=get_audit_log_writer(),
        dept_ref_service=get_dept_ref_service(),
        role_repo=get_role_repo(),
        event_bus=get_event_bus(),
    )


def get_user_app_service() -> UserApplicationService:
    return UserApplicationService(
        in_transaction=get_in_transaction(),
        user_repo=get_user_repo(),
        user_access_service=get_user_access_service(),
        dept_access_service=get_dept_access_service(),
        dept_repo=get_dept_repo(),
        user_role_repo=get_user_role_repo(),
        api_key_repo=get_api_key_repo(),
        preference_repo=get_preference_repo(),
        role_repo=get_role_repo(),
        user_role_assignment_service=get_user_role_assignment_service(),
        audit_service=get_audit_service(),
        audit_log_writer=get_audit_log_writer(),
        dept_ref_service=get_dept_ref_service(),
        session_manager=get_session_manager(),
        current_user_repo=get_current_user_repo(),
        event_bus=get_event_bus(),
        avatar_storage=get_avatar_storage(),
    )


def get_resource_app_service() -> ResourceApplicationService:
    return ResourceApplicationService(
        in_transaction=get_in_transaction(),
        resource_repo=get_resource_repo(),
        role_repo=get_role_repo(),
        audit_service=get_audit_service(),
        audit_log_writer=get_audit_log_writer(),
        permission_users_query=get_permission_users_query(),
        event_bus=get_event_bus(),
    )


def get_role_repo() -> RoleRepository:
    return _repos.RoleRepositoryTortoiseImpl()


def get_role_app_service() -> RoleApplicationService:
    return RoleApplicationService(
        in_transaction=get_in_transaction(),
        role_repo=get_role_repo(),
        permission_exists_query=get_permission_exists_query(),
        dept_repo=get_dept_repo(),
        audit_service=get_audit_service(),
        audit_log_writer=get_audit_log_writer(),
        dept_ref_service=get_dept_ref_service(),
        user_role_repo=get_user_role_repo(),
        event_bus=get_event_bus(),
    )


def get_user_role_repo() -> UserRoleRepository:
    return _repos.UserRoleRepositoryTortoiseImpl()


def get_user_role_assignment_service() -> UserRoleAssignmentService:
    return UserRoleAssignmentService(get_user_role_repo())


def get_user_role_app_service() -> UserRoleApplicationService:
    return UserRoleApplicationService(
        in_transaction=get_in_transaction(),
        user_repo=get_user_repo(),
        role_repo=get_role_repo(),
        user_role_repo=get_user_role_repo(),
        user_access_service=get_user_access_service(),
        user_role_assignment_service=get_user_role_assignment_service(),
        audit_log_writer=get_audit_log_writer(),
        event_bus=get_event_bus(),
    )


# provider → 实现；cache 连接暂未单独声明 provider，缺省等于连接的 backend
_CURRENT_USER_REPO_IMPLS: dict[str, type[CurrentUserRepository]] = {
    'redis': CurrentUserRepositoryRedisImpl,
}
_SESSION_MANAGER_IMPLS: dict[str, type[SessionManagerPort]] = {
    'redis': SessionManagerJWTRedisAdapter,
}


def get_cache_client() -> Any:
    return cache.get_cache()


def get_current_user_repo() -> CurrentUserRepository:
    provider = cache.get_cache_provider()
    impl = _CURRENT_USER_REPO_IMPLS.get(provider)
    if impl is None:
        raise RuntimeError(f'未注册的缓存实现：current_user_repo/{provider}')
    return impl(get_cache_client())


def get_effective_permission_query() -> EffectivePermissionQuery:
    return _queries.EffectivePermissionQueryTortoiseImpl()


def get_affected_users_query() -> UsersAffectedByDeptChangeQuery:
    return _queries.UsersAffectedByDeptChangeQueryTortoiseImpl()


def get_permission_users_query() -> UsersAffectedByPermissionChangeQuery:
    return _queries.UsersAffectedByPermissionChangeQueryTortoiseImpl()


def get_permission_exists_query() -> PermissionExistsQuery:
    return _queries.PermissionExistsQueryTortoiseImpl()


def get_session_manager() -> SessionManagerPort:
    provider = cache.get_cache_provider()
    impl = _SESSION_MANAGER_IMPLS.get(provider)
    if impl is None:
        raise RuntimeError(f'未注册的缓存实现：session_manager/{provider}')
    return impl(get_cache_client())


def get_current_user_snapshot_service() -> CurrentUserSnapshotService:
    return CurrentUserSnapshotService(
        user_repo=get_user_repo(),
        current_user_repo=get_current_user_repo(),
        effective_permission_query=get_effective_permission_query(),
        data_scope_service=get_data_scope_service(),
        dept_repo=get_dept_repo(),
    )


def get_current_user_app_service() -> CurrentUserApplicationService:
    return CurrentUserApplicationService(
        user_repo=get_user_repo(),
        current_user_repo=get_current_user_repo(),
        current_user_snapshot=get_current_user_snapshot_service(),
        session_manager=get_session_manager(),
        audit_log_writer=get_audit_log_writer(),
        in_transaction=get_in_transaction(),
        session_ttl_seconds=IAM_SETTINGS.jwt_config.expire_minutes * 60,
    )


def get_api_key_auth_service() -> ApiKeyAuthenticationService:
    return ApiKeyAuthenticationService(
        api_key_repo=get_api_key_repo(),
        current_user_snapshot=get_current_user_snapshot_service(),
    )


# 用户侧 API Key 回收站展示期限（天）；后续接在线配置，先由组合根注入常量
API_KEY_SELF_RECYCLE_RETENTION_DAYS = 30


def get_api_key_app_service() -> ApiKeyApplicationService:
    return ApiKeyApplicationService(
        api_key_repo=get_api_key_repo(),
        user_repo=get_user_repo(),
        resource_repo=get_resource_repo(),
        audit_log_writer=get_audit_log_writer(),
        in_transaction=get_in_transaction(),
        self_recycle_retention_days=API_KEY_SELF_RECYCLE_RETENTION_DAYS,
    )


def get_authentication_service() -> AuthenticationApplicationService:
    return AuthenticationApplicationService(
        session_auth=get_current_user_app_service(),
        api_key_auth=get_api_key_auth_service(),
    )


# adapter 选择：provider（同 backend 内的厂商差异）→ 专用实现；backend → 通用兜底。
# 都未命中即 fail-fast：连错 backend 在启动装配时就报错，而不是运行时 AttributeError。
_AVATAR_STORAGE_ADAPTERS: dict[str, type[AvatarStoragePort]] = {
    'rustfs': AvatarStorageS3RustFSAdapter,
}
_AVATAR_STORAGE_BACKEND_FALLBACKS: dict[str, type[AvatarStoragePort]] = {
    's3': AvatarStorageS3Adapter,
}


def get_avatar_storage() -> AvatarStoragePort | None:
    """未配置 iam.avatar_storage 时返回 None（个人中心不启用头像）。"""
    cfg = IAM_SETTINGS.avatar_storage
    if cfg is None:
        return None
    connection = cfg.connection
    provider = object_storage.get_object_storage_provider(connection)
    adapter_cls = _AVATAR_STORAGE_ADAPTERS.get(provider) or \
        _AVATAR_STORAGE_BACKEND_FALLBACKS.get(
            object_storage.get_object_storage_backend(connection))
    if adapter_cls is None:
        raise RuntimeError(f'未注册的头像存储实现：provider={provider}')
    return adapter_cls(object_storage.get_object_storage_client(connection))
