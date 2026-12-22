"""collaboration 的组合根：HTTP / bootstrap / python api 共用的 `get_*`。

方言实现经 `persistence.module_infra(模块, 子模块)` 取；adapter 延迟导入，
避免 iam / monitor 公开 API 与模块组合根形成模块级循环。
"""
from app.collaboration.application.common.event_handlers import (
    GroupAuthzProjectionHandler,
)
from app.collaboration.application.common.ports import (
    AuditLogWriterPort,
    AuthenticationPort,
    GroupAuthzPort,
    UserDirectoryPort,
)
from app.collaboration.application.common.services import (
    GroupAccessService,
    GroupOwnerRefService,
    GroupRefService,
    OperatorContextService,
    UserCleanupService,
    UserRefService,
)
from app.collaboration.application.group.services import GroupApplicationService
from app.collaboration.application.group_join_request.services import (
    GroupJoinRequestApplicationService,
)
from app.collaboration.application.group_member.services import (
    GroupMemberApplicationService,
)
from app.collaboration.application.group_relation.services import (
    GroupRelationApplicationService,
)
from app.collaboration.application.group_relation_request.services import (
    GroupRelationRequestApplicationService,
)
from app.collaboration.application.group_resource.services import (
    GroupResourceApplicationService,
)
from app.collaboration.application.group_resource_share.services import (
    GroupResourceShareApplicationService,
)
from app.collaboration.application.group_resource_transfer.services import (
    GroupResourceTransferApplicationService,
)
from app.collaboration.domain.group.repositories import GroupRepository
from app.collaboration.domain.group.services import GroupOwnershipService
from app.collaboration.domain.group_join_request.repositories import (
    GroupJoinRequestRepository,
)
from app.collaboration.domain.group_member.repositories import GroupMemberRepository
from app.collaboration.domain.group_relation.repositories import GroupRelationRepository
from app.collaboration.domain.group_relation_request.repositories import (
    GroupRelationRequestRepository,
)
from app.collaboration.domain.group_resource.repositories import (
    GroupResourceRepository,
)
from app.collaboration.domain.group_resource_share.repositories import (
    GroupResourceShareRepository,
)
from app.collaboration.domain.group_resource_transfer.repositories import (
    GroupResourceTransferRepository,
)
from app.collaboration.infrastructure.settings import COLLABORATION_SETTINGS
from app.core import get_event_bus
from app.core.domain.units_of_work import InTransactionType
from app.core.infrastructure import persistence

_repos = persistence.module_infra('collaboration', 'repositories')


def get_in_transaction() -> InTransactionType:
    return persistence.get_in_transaction('collaboration')


def get_group_repo() -> GroupRepository:
    return _repos.GroupRepositoryTortoiseImpl()


def get_group_member_repo() -> GroupMemberRepository:
    return _repos.GroupMemberRepositoryTortoiseImpl()


def get_group_join_request_repo() -> GroupJoinRequestRepository:
    return _repos.GroupJoinRequestRepositoryTortoiseImpl()


def get_group_relation_repo() -> GroupRelationRepository:
    return _repos.GroupRelationRepositoryTortoiseImpl()


def get_group_relation_request_repo() -> GroupRelationRequestRepository:
    return _repos.GroupRelationRequestRepositoryTortoiseImpl()


def get_group_resource_repo() -> GroupResourceRepository:
    return _repos.GroupResourceRepositoryTortoiseImpl()


def get_group_resource_share_repo() -> GroupResourceShareRepository:
    return _repos.GroupResourceShareRepositoryTortoiseImpl()


def get_group_resource_transfer_repo() -> GroupResourceTransferRepository:
    return _repos.GroupResourceTransferRepositoryTortoiseImpl()


def get_authentication() -> AuthenticationPort:
    from app.collaboration.infrastructure.adapters.authentication_adapter import (
        AuthenticationAdapter,
    )
    return AuthenticationAdapter()


def get_user_directory() -> UserDirectoryPort:
    from app.collaboration.infrastructure.adapters.user_directory_adapter import (
        UserDirectoryAdapter,
    )
    return UserDirectoryAdapter()


def get_audit_log_writer() -> AuditLogWriterPort:
    from app.collaboration.infrastructure.adapters.audit_log_writer_adapter import (
        AuditLogWriterAdapter,
    )
    return AuditLogWriterAdapter()


def get_group_authz() -> GroupAuthzPort:
    from app.collaboration.infrastructure.adapters.group_authz_adapter import (
        GroupAuthzAdapter,
    )
    config = COLLABORATION_SETTINGS.group_authz
    return GroupAuthzAdapter(
        connection=config.connection, timeout_seconds=config.timeout_seconds)


def get_group_authz_projection_handler() -> GroupAuthzProjectionHandler:
    return GroupAuthzProjectionHandler(
        get_group_authz(),
        get_group_repo(),
        get_group_member_repo(),
        get_group_relation_repo(),
        get_group_resource_repo(),
        get_group_resource_share_repo(),
    )


def get_user_refs() -> UserRefService:
    return UserRefService(get_user_directory())


def get_operator_context_service() -> OperatorContextService:
    return OperatorContextService(get_user_refs())


def get_group_refs() -> GroupRefService:
    return GroupRefService(get_group_repo())


def get_group_owner_refs() -> GroupOwnerRefService:
    return GroupOwnerRefService(get_group_repo(), get_user_refs())


def get_group_access_service() -> GroupAccessService:
    return GroupAccessService(get_group_repo(), get_group_authz())


def get_user_cleanup_service() -> UserCleanupService:
    return UserCleanupService(
        in_transaction=get_in_transaction(),
        group_repo=get_group_repo(),
        member_repo=get_group_member_repo(),
        join_request_repo=get_group_join_request_repo(),
        share_repo=get_group_resource_share_repo(),
        authz=get_group_authz(),
        event_bus=get_event_bus(),
        user_directory=get_user_directory(),
    )


def get_group_ownership_service() -> GroupOwnershipService:
    return GroupOwnershipService(
        group_repo=get_group_repo(),
        member_repo=get_group_member_repo(),
    )


def get_group_app_service() -> GroupApplicationService:
    return GroupApplicationService(
        in_transaction=get_in_transaction(),
        group_repo=get_group_repo(),
        member_repo=get_group_member_repo(),
        join_request_repo=get_group_join_request_repo(),
        relation_repo=get_group_relation_repo(),
        request_repo=get_group_relation_request_repo(),
        transfer_repo=get_group_resource_transfer_repo(),
        resource_repo=get_group_resource_repo(),
        share_repo=get_group_resource_share_repo(),
        ownership_service=get_group_ownership_service(),
        access=get_group_access_service(),
        owner_refs=get_group_owner_refs(),
        audit_log_writer=get_audit_log_writer(),
        event_bus=get_event_bus(),
    )


def get_group_member_app_service() -> GroupMemberApplicationService:
    return GroupMemberApplicationService(
        in_transaction=get_in_transaction(),
        member_repo=get_group_member_repo(),
        join_request_repo=get_group_join_request_repo(),
        access=get_group_access_service(),
        event_bus=get_event_bus(),
        owner_refs=get_group_owner_refs(),
        user_refs=get_user_refs(),
        audit_log_writer=get_audit_log_writer(),
    )


def get_group_join_request_app_service() -> GroupJoinRequestApplicationService:
    return GroupJoinRequestApplicationService(
        in_transaction=get_in_transaction(),
        group_repo=get_group_repo(),
        member_repo=get_group_member_repo(),
        join_request_repo=get_group_join_request_repo(),
        access=get_group_access_service(),
        event_bus=get_event_bus(),
        group_refs=get_group_refs(),
        user_refs=get_user_refs(),
        owner_refs=get_group_owner_refs(),
        audit_log_writer=get_audit_log_writer(),
    )


def get_group_relation_app_service() -> GroupRelationApplicationService:
    return GroupRelationApplicationService(
        in_transaction=get_in_transaction(),
        relation_repo=get_group_relation_repo(),
        access=get_group_access_service(),
        event_bus=get_event_bus(),
        group_refs=get_group_refs(),
        audit_log_writer=get_audit_log_writer(),
    )


def get_group_relation_request_app_service() -> GroupRelationRequestApplicationService:
    return GroupRelationRequestApplicationService(
        in_transaction=get_in_transaction(),
        request_repo=get_group_relation_request_repo(),
        relation_repo=get_group_relation_repo(),
        access=get_group_access_service(),
        event_bus=get_event_bus(),
        group_refs=get_group_refs(),
        user_refs=get_user_refs(),
        audit_log_writer=get_audit_log_writer(),
    )


def get_group_resource_app_service() -> GroupResourceApplicationService:
    return GroupResourceApplicationService(
        in_transaction=get_in_transaction(),
        resource_repo=get_group_resource_repo(),
        share_repo=get_group_resource_share_repo(),
        transfer_repo=get_group_resource_transfer_repo(),
        access=get_group_access_service(),
        event_bus=get_event_bus(),
        user_refs=get_user_refs(),
    )


def get_group_resource_share_app_service() -> GroupResourceShareApplicationService:
    return GroupResourceShareApplicationService(
        in_transaction=get_in_transaction(),
        resource_repo=get_group_resource_repo(),
        share_repo=get_group_resource_share_repo(),
        group_repo=get_group_repo(),
        access=get_group_access_service(),
        event_bus=get_event_bus(),
        operator_context=get_operator_context_service(),
        user_refs=get_user_refs(),
        audit_log_writer=get_audit_log_writer(),
    )


def get_group_resource_transfer_app_service(
) -> GroupResourceTransferApplicationService:
    return GroupResourceTransferApplicationService(
        in_transaction=get_in_transaction(),
        resource_repo=get_group_resource_repo(),
        transfer_repo=get_group_resource_transfer_repo(),
        group_repo=get_group_repo(),
        access=get_group_access_service(),
        event_bus=get_event_bus(),
        operator_context=get_operator_context_service(),
        audit_log_writer=get_audit_log_writer(),
    )
