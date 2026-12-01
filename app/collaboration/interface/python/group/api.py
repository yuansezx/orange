"""组公开 Python API。"""
from typing import Awaitable, Callable, cast
from uuid import UUID

from app.core import get_event_bus
from app.core.domain.event_bus import EventHandler
from app.core.domain.events import BaseEvent
from app.collaboration.domain.group.events import GroupDissolved
from app.collaboration.domain.shared.value_objects import GroupId
from app.collaboration.interface.dependences import (
    get_group_repo,
    get_group_scope_resolver,
)
from app.collaboration.interface.python.group.schemas import (
    GroupRefResp,
    GroupRoleItemResp,
    GroupRoleResp,
    GroupScopeResp,
)


async def get_group_refs(group_ids: list[UUID]) -> list[GroupRefResp]:
    """批量组引用（含已删组，按 id 去重由调用方自行处理）。"""
    if not group_ids:
        return []
    groups = await get_group_repo().get_by_ids(
        [GroupId(group_id) for group_id in group_ids], include_deleted=True)
    return [
        GroupRefResp(
            id=group.id.value,
            name=group.name,
            status=group.status,
            deleted=group.is_deleted,
        )
        for group in groups
    ]


async def get_group_scope(user_id: UUID) -> GroupScopeResp:
    """解析用户直接 / 派生 / 治理组、participants 可达组与有效角色。"""
    scope = await get_group_scope_resolver().resolve_scope(user_id)
    return GroupScopeResp(
        user_id=user_id,
        direct_group_ids=frozenset(group_id.value for group_id in scope.direct_group_ids),
        effective_group_ids=frozenset(
            group_id.value for group_id in scope.effective_group_ids),
        governance_group_ids=frozenset(
            group_id.value for group_id in scope.governance_group_ids),
        participant_group_ids=frozenset(
            group_id.value for group_id in scope.participant_group_ids),
        roles=[
            GroupRoleItemResp(group_id=group_id.value, role=role)
            for group_id, role in scope.roles.items()
        ],
    )


async def get_participants(group_id: UUID) -> list[UUID]:
    """某组的 participants 多层读闭包（用户 id）。"""
    return sorted(await get_group_scope_resolver().resolve_participants(
        GroupId(group_id)))


async def get_group_role(user_id: UUID, group_id: UUID) -> GroupRoleResp:
    """单组有效角色；不存在 / 无角色 → None。"""
    role = await get_group_scope_resolver().resolve_role(
        user_id, GroupId(group_id))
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
        await self._callback(dissolved.group_id, dissolved.operator_id)


def register_group_dissolved_listener(callback: GroupDissolvedCallback) -> None:
    """订阅「组被解散」事实，供模块级联软删本组资源。

    投递为 at-least-once（relay），回调须幂等；参数为裸 UUID，事件类型不跨模块。
    回调是系统维护路径，**不检查操作人的模块功能权限**；授权在解散命令处已校验。
    """
    get_event_bus().subscribe(GroupDissolved, _GroupDissolvedCallbackHandler(callback))
