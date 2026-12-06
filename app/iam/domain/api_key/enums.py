from enum import Enum


class ApiKeyStateEnum(str, Enum):
    """API Key 的展示 / 筛选状态（由 status、expires_at、revoked_at 派生）。

    优先级：REVOKED > EXPIRED > DISABLED > ACTIVE。
    「已失效」= REVOKED 或 EXPIRED；两者都是终态，只能彻底删除。
    """
    ACTIVE = 'active'
    DISABLED = 'disabled'
    EXPIRED = 'expired'
    REVOKED = 'revoked'
