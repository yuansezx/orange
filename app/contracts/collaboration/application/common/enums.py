"""collaboration 发布的词汇枚举（对应消费模块 `application/common/enums.py` 放置位置）。

纯词汇镜像，不含任何判定逻辑；值变化由契约测试锚定。
"""
from enum import Enum


class GroupStatusEnum(str, Enum):
    """group 生命周期状态（ACTIVE / ARCHIVED）；解散是软删，以 `deleted` 判别。"""
    ACTIVE = 'active'
    ARCHIVED = 'archived'


class GroupRoleEnum(str, Enum):
    """用户在某个 group 中的有效角色（展示值；授权判定仍按能力）。"""
    OWNER = 'owner'
    MANAGER = 'manager'
    MEMBER = 'member'
    GUEST = 'guest'


class GroupVisibilityEnum(str, Enum):
    """group 模型下资源的用户侧可见性（只决定读，不决定写）。"""
    SELF = 'self'
    GROUP = 'group'
    PARTICIPANTS = 'participants'


class GroupCapabilityEnum(str, Enum):
    """组内能力（调用 collaboration 判定 API 的授权词汇）。"""

    # ---- 组本身 ----
    GROUP_VIEW = 'group_view'
    GROUP_UPDATE = 'group_update'
    GROUP_MANAGE_MEMBERS = 'group_manage_members'
    GROUP_MANAGE_MANAGERS = 'group_manage_managers'
    GROUP_MANAGE_RELATIONS = 'group_manage_relations'
    GROUP_MANAGE_ACCESS = 'group_manage_access'
    GROUP_ARCHIVE = 'group_archive'
    GROUP_UNARCHIVE = 'group_unarchive'
    GROUP_DISSOLVE = 'group_dissolve'
    GROUP_TRANSFER_OWNER = 'group_transfer_owner'
    GROUP_LEAVE = 'group_leave'

    # ---- 组内资源 ----
    RESOURCE_CREATE = 'resource_create'
    RESOURCE_MANAGE_OWN = 'resource_manage_own'
    RESOURCE_MANAGE_ANY = 'resource_manage_any'
    RESOURCE_SHARE = 'resource_share'
    RESOURCE_SHARE_GROUP = 'resource_share_group'
    RESOURCE_TRANSFER_INITIATE = 'resource_transfer_initiate'
    RESOURCE_TRANSFER_APPROVE = 'resource_transfer_approve'
    RESOURCE_COPY = 'resource_copy'


class ResourcePermissionEnum(str, Enum):
    """资源对象上的权限入口（与引擎 `resource` 定义的 permission 同名）。

    `view` / `edit` 是模块鉴权入口；`shared` 表示经共享（`viewer_user` /
    `viewer_group->direct_view`）可见，用于 `list_allowed` 查「共享给我的资源 id」。
    """
    VIEW = 'view'
    EDIT = 'edit'
    SHARED = 'shared'


class ResourceShareTargetKindEnum(str, Enum):
    """资源共享受众类型（只读、不传递）。

    - `user`：个人（引擎 `viewer_user`）；
    - `group`：组，按目标组 `direct_view` 展开（引擎 `viewer_group`）。
    """
    USER = 'user'
    GROUP = 'group'
