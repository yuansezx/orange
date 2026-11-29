from enum import Enum


class GroupRelationRequestDirectionEnum(str, Enum):
    """参与关系请求的发起方向（两侧都是 owner/manager 才能发起 / 审批）。

    - `invite`：target 邀请 source 参与；
    - `apply`：source 申请加入 target。
    两者落地结果都是 `group_relation(source → target)`。
    """
    INVITE = 'invite'
    APPLY = 'apply'


class GroupRelationRequestStatusEnum(str, Enum):
    """请求生命周期状态。

    `pending` / `returned` 是**活跃**状态（未审批完成）；
    `accepted` / `rejected` / `cancelled` / `expired` 是终态，不可再撤销或删除。
    """
    PENDING = 'pending'
    RETURNED = 'returned'    # 退回修改：非终态，等发起侧修改后重新提交
    ACCEPTED = 'accepted'
    REJECTED = 'rejected'
    CANCELLED = 'cancelled'
    EXPIRED = 'expired'
