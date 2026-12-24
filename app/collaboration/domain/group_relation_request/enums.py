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
    `accepted` / `rejected` / `cancelled` / `invalidated` 是终态。
    同一组对允许多个活跃请求；一个通过后，其余活跃请求置为 `invalidated`。
    """
    PENDING = 'pending'
    RETURNED = 'returned'      # 退回修改：非终态，等发起侧修改后重新提交
    ACCEPTED = 'accepted'
    REJECTED = 'rejected'
    CANCELLED = 'cancelled'
    INVALIDATED = 'invalidated'  # 同组对另一请求已通过 / 关系已存在，本次审批失效
