from enum import Enum


class JoinGroupOutcomeEnum(str, Enum):
    """`POST /groups/{id}/join` 的结果（幂等）。"""
    JOINED = 'joined'                # DIRECT：已直接成为 member
    PENDING = 'pending'              # APPROVAL：申请待审批（新建或返回已有 pending）
    ALREADY_MEMBER = 'already_member'  # 已是直接成员 / 群主
