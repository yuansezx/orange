"""collaboration 对外 Python API。

其他模块只允许通过这里调用 collaboration；调用点收在对方 infrastructure 适配器/组合根。
跨模块 ID 一律传裸 UUID；枚举值按字符串稳定契约。
"""
from app.collaboration.interface.python.group import (
    GroupDissolvedCallback,
    GroupRefResp,
    GroupRoleItemResp,
    GroupRoleResp,
    GroupScopeResp,
    get_group_refs,
    get_group_role,
    get_group_scope,
    get_participants,
    register_group_dissolved_listener,
)
from app.collaboration.interface.python.group_resource import (
    RemoveGroupResourceReq,
    UpsertGroupResourceReq,
    remove_group_resource,
    upsert_group_resource,
)

__all__ = [
    'GroupDissolvedCallback',
    'GroupRefResp',
    'GroupRoleItemResp',
    'GroupRoleResp',
    'GroupScopeResp',
    'RemoveGroupResourceReq',
    'UpsertGroupResourceReq',
    'get_group_refs',
    'get_group_role',
    'get_group_scope',
    'get_participants',
    'register_group_dissolved_listener',
    'remove_group_resource',
    'upsert_group_resource',
]
