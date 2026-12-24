from enum import Enum


class GroupResourceTransferStatusEnum(str, Enum):
    """资源转移请求生命周期。

    `pending` 是活跃状态；`accepted / rejected / cancelled / invalidated` 是终态。
    同一资源同时只允许一条活跃请求（唯一键 `active_key` 兜底）。
    """
    PENDING = 'pending'
    ACCEPTED = 'accepted'
    REJECTED = 'rejected'
    CANCELLED = 'cancelled'
    INVALIDATED = 'invalidated'
