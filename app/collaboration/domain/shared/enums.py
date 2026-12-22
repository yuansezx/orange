from enum import Enum


class SortOrderEnum(str, Enum):
    """列表排序方向（单字段排序用）。"""
    ASC = 'asc'
    DESC = 'desc'


class GroupOwnerKindEnum(str, Enum):
    """group 的 owner 主体类型。

    一个 group 只有一个 owner principal；owner 是 group 时，
    该 group 的角色经引擎 `owner_group` 边按同档透传。
    """
    USER = 'user'
    GROUP = 'group'


class GroupStatusEnum(str, Enum):
    """group 生命周期状态（ACTIVE / ARCHIVED）。

    **不含「已删除」**——解散是软删，以 `deleted_at` 判别，与 status 正交。
    """
    ACTIVE = 'active'
    ARCHIVED = 'archived'


class GroupJoinModeEnum(str, Enum):
    """组对外加入方式（与 `searchable` 正交）。

    - `disabled`：不开放加入（默认，私有；只能由 owner / manager 直接添加）；
    - `approval`：提交申请，由 manager+ 审批；
    - `direct`：可直接加入成为 member。
    """
    DISABLED = 'disabled'
    APPROVAL = 'approval'
    DIRECT = 'direct'


class GroupRoleEnum(str, Enum):
    """用户在某个 group 中的**有效角色**（展示值，由引擎推导）。

    有效角色由直接成员 / owner 组 / 参与关系按完整 ReBAC 图推导，
    不落库、不落引擎；应用层只把它用于 `my_role` 等展示，不用它做授权判定。
    """
    OWNER = 'owner'
    MANAGER = 'manager'
    MEMBER = 'member'
    GUEST = 'guest'

    @property
    def rank(self) -> int:
        """角色强弱（展示排序用）：OWNER > MANAGER > MEMBER > GUEST。

        授权判定一律交给引擎的具体能力，不使用该排序。
        """
        return _GROUP_ROLE_RANK[self]


_GROUP_ROLE_RANK: dict[GroupRoleEnum, int] = {
    GroupRoleEnum.GUEST: 0,
    GroupRoleEnum.MEMBER: 1,
    GroupRoleEnum.MANAGER: 2,
    GroupRoleEnum.OWNER: 3,
}


class GroupRelationRoleEnum(str, Enum):
    """参与关系**可授予**的角色上限。

    owner 只能由 `group.owner_*` / `owner_group` 表达，不能通过参与关系授予。
    `guest` 上限用于跨组只读协作（材料撰写、联络员等）。
    """
    MANAGER = 'manager'
    MEMBER = 'member'
    GUEST = 'guest'

    def as_group_role(self) -> GroupRoleEnum:
        return GroupRoleEnum(self.value)


class GroupMemberRoleEnum(str, Enum):
    """直接成员**可授予**的角色。

    owner 由 `Group.owner_*` 表达；其余三档都可作为直接成员角色。
    """
    MANAGER = 'manager'
    MEMBER = 'member'
    GUEST = 'guest'

    def as_group_role(self) -> GroupRoleEnum:
        return GroupRoleEnum(self.value)


class GroupVisibilityEnum(str, Enum):
    """group 模型下资源的用户侧可见性（只决定读，不决定写）。

    - `self`：创建者本人；组 manager/owner 走治理读可见；
    - `group`：归属组的**直接成员**（`direct_view`，不含 owner 组 / 参与关系派生）；
    - `participants`：归属组的**全部参与者**（含派生、多层闭包）。

    不复用 iam 的 `DataScopeEnum`：前者管内容给谁看，后者管管理员能治理哪些行。
    """
    SELF = 'self'
    GROUP = 'group'
    PARTICIPANTS = 'participants'
