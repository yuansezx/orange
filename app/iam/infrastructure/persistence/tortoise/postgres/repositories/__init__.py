"""iam 的仓储实现汇总。新增聚合根时在这里补导出。"""
from .api_key import ApiKeyRepositoryTortoiseImpl
from .dept import DeptRepositoryTortoiseImpl
from .preference import UserPreferenceRepositoryTortoiseImpl
from .resource import ResourceRepositoryTortoiseImpl
from .role import RoleRepositoryTortoiseImpl
from .user import UserRepositoryTortoiseImpl
from .user_role_assignment import UserRoleRepositoryTortoiseImpl

__all__ = [
    'ApiKeyRepositoryTortoiseImpl',
    'DeptRepositoryTortoiseImpl',
    'ResourceRepositoryTortoiseImpl',
    'RoleRepositoryTortoiseImpl',
    'UserPreferenceRepositoryTortoiseImpl',
    'UserRepositoryTortoiseImpl',
    'UserRoleRepositoryTortoiseImpl',
]
