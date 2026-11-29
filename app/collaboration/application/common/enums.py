"""collaboration 应用层的本地枚举（镜像 iam 公开契约中的取值）。"""
from enum import Enum


class UserTypeEnum(str, Enum):
    ADMIN_CREATED = 'admin_created'
    SELF_REGISTERED = 'self_registered'
    SYSTEM = 'system'
    SUPER_ADMIN = 'super_admin'


class AuthMethodEnum(str, Enum):
    """单次认证来源（iam `AuthContext` 的本地镜像，用于审计）。"""
    PASSWORD = 'password'
    SESSION = 'session'
    API_KEY = 'api_key'
    OAUTH = 'oauth'
