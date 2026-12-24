from enum import Enum


class ResourcePermissionEnum(str, Enum):
    """资源对象上的权限入口（与引擎 `resource` 定义的 permission 同名）。

    - `view` / `edit`：模块鉴权入口；
    - `shared`：共享（`viewer_user` / `viewer_group->direct_view`）给我带来的可见性，
      用于查询「共享给我的资源 id」，不授予编辑权。
    """
    VIEW = 'view'
    EDIT = 'edit'
    SHARED = 'shared'
