from enum import Enum


class GroupJoinRequestStatusEnum(str, Enum):
    """入组申请生命周期状态。

    `pending` 活跃；`accepted` / `rejected` / `cancelled` / `invalidated` 终态。
    终态后可重新申请（新行）；同一用户在同一组同时只有一条 pending。
    """
    PENDING = 'pending'
    ACCEPTED = 'accepted'
    REJECTED = 'rejected'
    CANCELLED = 'cancelled'
    INVALIDATED = 'invalidated'
