from enum import Enum


class SortOrderEnum(str, Enum):
    """列表排序方向（单字段排序用）。"""
    ASC = 'asc'
    DESC = 'desc'


class GroupOwnerKindEnum(str, Enum):
    """group 的 owner 主体类型。

    一个 group 只有一个 owner principal；owner 是 group 时，
    该 group 的直接成员按 `min(owner, 在 owner 组的角色)` 一跳映射。
    """
    USER = 'user'
    GROUP = 'group'


class GroupStatusEnum(str, Enum):
    """group 生命周期状态（ACTIVE / ARCHIVED）。

    **不含「已删除」**——解散是软删，以 `deleted_at` 判别，与 status 正交。
    """
    ACTIVE = 'active'
    ARCHIVED = 'archived'


class GroupRoleEnum(str, Enum):
    """用户在某个 group 中的**有效角色**。

    由「直接成员 / owner 映射 / 参与关系」按一跳 min/max 合成，不落库、不传递。
    `guest` 是只读访客（看组 + 退出），只能作为直接成员授予。
    """
    OWNER = 'owner'
    MANAGER = 'manager'
    MEMBER = 'member'
    GUEST = 'guest'

    @property
    def rank(self) -> int:
        """角色强弱：OWNER > MANAGER > MEMBER > GUEST。有效角色取 max、派生角色取 min。"""
        return _GROUP_ROLE_RANK[self]


_GROUP_ROLE_RANK: dict[GroupRoleEnum, int] = {
    GroupRoleEnum.GUEST: 0,
    GroupRoleEnum.MEMBER: 1,
    GroupRoleEnum.MANAGER: 2,
    GroupRoleEnum.OWNER: 3,
}


class GroupRelationRoleEnum(str, Enum):
    """参与关系**可授予**的角色。

    owner 只能由 `group.owner_*` 表达，不能通过参与关系授予；guest 也不通过参与关系授予。
    """
    MANAGER = 'manager'
    MEMBER = 'member'

    def as_group_role(self) -> GroupRoleEnum:
        return GroupRoleEnum(self.value)


class GroupMemberRoleEnum(str, Enum):
    """直接成员**可授予**的角色。

    owner 由 `Group.owner_*` 表达；guest 是只读访客，只作为直接成员授予，
    不参与参与关系（关系仍只授予 manager / member）。
    """
    MANAGER = 'manager'
    MEMBER = 'member'
    GUEST = 'guest'

    def as_group_role(self) -> GroupRoleEnum:
        return GroupRoleEnum(self.value)


class GroupVisibilityEnum(str, Enum):
    """group 模型下资源的用户侧可见性（只决定读，不决定写）。

    - `self`：创建者本人；组 manager/owner 走治理读可见；
    - `group`：归属组的直接成员 + 一跳派生成员；
    - `participants`：归属组的多层参与者闭包（只读）。

    不复用 iam 的 `DataScopeEnum`：前者管内容给谁看，后者管管理员能治理哪些行。
    """
    SELF = 'self'
    GROUP = 'group'
    PARTICIPANTS = 'participants'
