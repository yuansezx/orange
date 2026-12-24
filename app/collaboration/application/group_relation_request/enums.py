from enum import Enum


class GroupRelationRequestViewEnum(str, Enum):
    """按组查看请求的视角。"""
    INBOX = 'inbox'    # 需要本组处理：待本组审批 + 退回给本组修改
    OUTBOX = 'outbox'  # 本组发起的请求（含终态）
    ALL = 'all'        # 与本组相关的全部请求
