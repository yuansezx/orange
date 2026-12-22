"""collaboration 的表模型汇总。

拆包后**必须**在此导出全部模型：Tortoise 只 import 该路径并扫描模块属性找模型。
新增实体时，记得在这里补一行导出。
"""
from .event_outbox import CollaborationEventOutboxModel
from .group import GroupModel
from .group_join_request import GroupJoinRequestModel
from .group_member import GroupMemberModel
from .group_relation import GroupRelationModel
from .group_relation_request import GroupRelationRequestModel
from .group_resource import GroupResourceModel
from .group_resource_share import GroupResourceShareModel
from .group_resource_transfer import GroupResourceTransferModel

__all__ = [
    'CollaborationEventOutboxModel',
    'GroupJoinRequestModel',
    'GroupMemberModel',
    'GroupModel',
    'GroupRelationModel',
    'GroupRelationRequestModel',
    'GroupResourceModel',
    'GroupResourceShareModel',
    'GroupResourceTransferModel',
]
