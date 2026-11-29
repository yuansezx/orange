"""协作授权模型的纯规则（无 IO）。

有效角色 = max(直接成员, owner 映射, 参与关系派生)；派生角色 = min(关系角色, 源组直接角色)。
这里只做角色格的 min/max，加载数据与查询留给 `GroupScopeResolver`。
"""
from app.collaboration.domain.shared.enums import GroupRelationRoleEnum, GroupRoleEnum


def max_role(*roles: GroupRoleEnum | None) -> GroupRoleEnum | None:
    """取最强角色（忽略 None）；全为空 → None。"""
    candidates = [role for role in roles if role is not None]
    if not candidates:
        return None
    return max(candidates, key=lambda role: role.rank)


def min_role(*roles: GroupRoleEnum | None) -> GroupRoleEnum | None:
    """取最弱角色；任一为 None → None（派生不成立）。"""
    if any(role is None for role in roles):
        return None
    return min(roles, key=lambda role: role.rank)  # type: ignore[type-var]


def derive_relation_role(relation_role: GroupRelationRoleEnum,
                         source_role: GroupRoleEnum | None) -> GroupRoleEnum | None:
    """参与关系派生：`min(关系角色, 用户在 source 组的直接角色)`。

    只认**直接成员**角色——owner 映射不参与该派生（与设计一致：一跳、不传递）。
    """
    if source_role is None:
        return None
    return min_role(relation_role.as_group_role(), source_role)
