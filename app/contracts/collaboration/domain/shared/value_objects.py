"""collaboration 发布的组相关值对象（对应消费模块 `domain/shared/value_objects.py` 放置位置）。"""
from app.core.domain.value_objects import BaseEntityId


class GroupId(BaseEntityId):
    """协作组 id（共享词汇：消费模块直接 import 本类，不要退回裸 UUID）。"""
    pass


class ResourceShareId(BaseEntityId):
    """资源分享（共享行）id；撤销共享时按它定位。"""
    pass
