from enum import Enum


class GroupResourceTransferActionEnum(str, Enum):
    ACCEPT = 'accept'
    REJECT = 'reject'
    CANCEL = 'cancel'


class GroupResourceTransferViewEnum(str, Enum):
    """转移请求列表视角：待我审批 / 我发起的 / 全部。"""
    INBOX = 'inbox'
    OUTBOX = 'outbox'
    ALL = 'all'
