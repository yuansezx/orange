"""组公开 Python API。

判定原语（can / can_resource / list_allowed）与展示辅助（scope / role / participants）
都经 application 服务访问引擎；跨模块不暴露引擎对象 / schema / tuple。
集中判定只返回引擎事实，不含超管旁路（超管旁路归入口功能码 / 管理侧）。
"""
from collections.abc import Awaitable, Callable
from typing import cast
from uuid import UUID

from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.events import (
    GroupDissolved,
    GroupHardDeleted,
    GroupRestored,
)
from app.collaboration.domain.group_resource.enums import ResourcePermissionEnum
from app.collaboration.domain.shared.value_objects import GroupId
from app.collaboration.interface.dependences import (
    get_group_access_service,
    get_group_refs as get_group_ref_service,
)
from app.collaboration.interface.python.group.schemas import (
    GroupRefResp,
    GroupRoleItemResp,
    GroupRoleResp,
    GroupScopeResp,
)
from app.contracts.iam import UserId
from app.core import get_event_bus
from app.core.domain.event_bus import EventHandler
from app.core.domain.events import BaseEvent


async def get_group_refs(group_ids: list[UUID]) -> list[GroupRefResp]:
    """批量组引用（含已删组，按 id 去重由调用方自行处理）。"""
    refs = await get_group_ref_service().get_refs(
        [GroupId(group_id) for group_id in group_ids])
    return [
        GroupRefResp(
            id=ref.id.value,
            name=ref.name,
            status=ref.status,
            deleted=ref.deleted,
        )
        for ref in refs
    ]


# ---------------- 判定原语 ----------------

async def can(user_id: UUID, group_id: UUID, capability: str) -> bool:
    """用户是否具备组内某能力；`capability` 为 `GroupCapabilityEnum` 的字符串值。"""
    return await get_group_access_service().can_capability(
        UserId(user_id), GroupId(group_id), GroupCapabilityEnum(capability))


async def can_resource(*, user_id: UUID, module_code: str, resource_type: str,
                       resource_id: UUID, permission: str) -> bool:
    """用户能否查看 / 编辑某资源；`permission` 为 `view` / `edit`。"""
    return await get_group_access_service().can_resource(
        UserId(user_id),
        module_code=module_code,
        resource_type=resource_type,
        resource_id=resource_id,
        permission=ResourcePermissionEnum(permission),
    )


async def list_allowed(*, user_id: UUID, module_code: str, resource_type: str,
                       permission: str) -> list[UUID]:
    """用户在某模块资源类型下具备权限的资源 id（Authorize-then-Fetch 用）。"""
    resource_ids = await get_group_access_service().list_allowed_resources(
        UserId(user_id),
        module_code=module_code,
        resource_type=resource_type,
        permission=ResourcePermissionEnum(permission),
    )
    return sorted(resource_ids)


# ---------------- 展示辅助 ----------------

async def get_group_scope(user_id: UUID) -> GroupScopeResp:
    """解析用户直接 / 派生 / 治理组、participants 可达组与有效角色。"""
    scope = await get_group_access_service().resolve_scope(UserId(user_id))
    return GroupScopeResp(
        user_id=scope.user_id.value,
        direct_group_ids=frozenset(
            group_id.value for group_id in scope.direct_group_ids),
        effective_group_ids=frozenset(
            group_id.value for group_id in scope.effective_group_ids),
        governance_group_ids=frozenset(
            group_id.value for group_id in scope.governance_group_ids),
        participant_group_ids=frozenset(
            group_id.value for group_id in scope.participant_group_ids),
        roles=[
            GroupRoleItemResp(group_id=item.group_id.value, role=item.role)
            for item in scope.roles
        ],
    )


async def resolve_roles(user_id: UUID) -> list[GroupRoleItemResp]:
    """用户在各组的有效角色（展示值；授权判定仍按能力）。"""
    roles = await get_group_access_service().resolve_roles(UserId(user_id))
    return [
        GroupRoleItemResp(group_id=group_id.value, role=role)
        for group_id, role in roles.items()
    ]


async def get_participants(group_id: UUID) -> list[UUID]:
    """某组的 participants 多层闭包（用户 id）。"""
    user_ids = await get_group_access_service().participants(GroupId(group_id))
    return sorted(user_id.value for user_id in user_ids)


async def get_group_role(user_id: UUID, group_id: UUID) -> GroupRoleResp:
    """单组有效角色；不存在 / 无角色 → None。"""
    role = await get_group_access_service().resolve_role_for_user(
        UserId(user_id), GroupId(group_id))
    return GroupRoleResp(group_id=group_id, role=role)


# ---------------- 生命周期事件订阅（组解散） ----------------

GroupDissolvedCallback = Callable[[UUID, UUID], Awaitable[None]]


class _GroupDissolvedCallbackHandler(EventHandler):
    """把事件适配成 `(group_id, operator_id)` 裸 UUID 回调。"""

    def __init__(self, callback: GroupDissolvedCallback) -> None:
        self._callback = callback

    async def handle(self, event: BaseEvent) -> None:
        # 总线按事件类型订阅，这里只会收到 GroupDissolved
        dissolved = cast(GroupDissolved, event)
        await self._callback(dissolved.group_id, dissolved.operator_id.value)


def register_group_dissolved_listener(callback: GroupDissolvedCallback) -> None:
    """订阅「组被解散」事实，供模块级联软删本组资源。

    投递为 at-least-once（relay），回调须幂等；参数为裸 UUID，事件类型不跨模块。
    回调是系统维护路径，**不检查操作人的模块功能权限**；授权在解散命令处已校验。
    """
    get_event_bus().subscribe(GroupDissolved, _GroupDissolvedCallbackHandler(callback))


# ---------------- 生命周期事件订阅（组恢复） ----------------

GroupRestoredCallback = Callable[[UUID, UUID], Awaitable[None]]


class _GroupRestoredCallbackHandler(EventHandler):
    """把事件适配成 `(group_id, operator_id)` 裸 UUID 回调。"""

    def __init__(self, callback: GroupRestoredCallback) -> None:
        self._callback = callback

    async def handle(self, event: BaseEvent) -> None:
        # 总线按事件类型订阅，这里只会收到 GroupRestored
        restored = cast(GroupRestored, event)
        await self._callback(restored.group_id, restored.operator_id.value)


def register_group_restored_listener(callback: GroupRestoredCallback) -> None:
    """订阅「组被恢复」事实，供模块按自己的保留期决定是否复活本组资源。

    投递为 at-least-once（relay），回调须幂等；参数为裸 UUID，事件类型不跨模块。
    恢复只保证组行与随解散级联软删的成员 / 关系；模块资源是否复活由模块判定。
    """
    get_event_bus().subscribe(GroupRestored, _GroupRestoredCallbackHandler(callback))


# ---------------- 生命周期事件订阅（组彻底删除） ----------------

GroupHardDeletedCallback = Callable[[UUID, UUID], Awaitable[None]]


class _GroupHardDeletedCallbackHandler(EventHandler):
    """把事件适配成 `(group_id, operator_id)` 裸 UUID 回调。"""

    def __init__(self, callback: GroupHardDeletedCallback) -> None:
        self._callback = callback

    async def handle(self, event: BaseEvent) -> None:
        # 总线按事件类型订阅，这里只会收到 GroupHardDeleted
        hard_deleted = cast(GroupHardDeleted, event)
        await self._callback(hard_deleted.group_id, hard_deleted.operator_id.value)


def register_group_hard_deleted_listener(
        callback: GroupHardDeletedCallback) -> None:
    """订阅「组被彻底删除」事实，供模块物理清理本组资源。

    collaboration 只清理自己的事实（成员 / 关系 / 请求 / 转移 / 资源索引 / 共享行），
    **不跨模块删除模块数据**；模块据此清理自己的资源与产物。
    投递为 at-least-once（relay），回调须幂等；参数为裸 UUID，事件类型不跨模块。
    回调是系统维护路径，**不检查操作人的模块功能权限**；授权在硬删命令处已校验。
    """
    get_event_bus().subscribe(
        GroupHardDeleted, _GroupHardDeletedCallbackHandler(callback))
