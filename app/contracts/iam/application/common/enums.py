"""iam 发布的身份/认证枚举（对应模块 `application/common/enums.py` 放置位置）。"""
from enum import Enum


class UserTypeEnum(str, Enum):
    ADMIN_CREATED = "admin_created"  # 管理员创建的
    SELF_REGISTERED = "self_registered"  # 自己注册
    SYSTEM = "system"  # 系统用户
    SUPER_ADMIN = "super_admin"  # “逃生舱”，仅初始化时创建首个用户使用，不可滥用


class AuthMethodEnum(str, Enum):
    """单次认证的来源 / 凭据类型（审计与安全策略用；**不是用户属性**）。"""
    PASSWORD = "password"  # 登录事件
    SESSION = "session"    # 第一方 Bearer 会话
    API_KEY = "api_key"    # 用户 API Key（PAT）
    OAUTH = "oauth"        # 第三方委派（预留）
