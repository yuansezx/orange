from enum import Enum


class ResourcePermissionEnum(str, Enum):
    """资源对象上的鉴权入口（与引擎 `resource` 定义的 permission 同名）。"""
    VIEW = 'view'
    EDIT = 'edit'
