from enum import Enum


class GroupRelationSideEnum(str, Enum):
    """查看某组的参与关系时站哪一侧。"""
    OUTGOING = 'outgoing'   # 该组作为 source 参与到的组
    INCOMING = 'incoming'   # 参与到该组的 source 组
