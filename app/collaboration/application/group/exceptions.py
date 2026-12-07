from app.core.exceptions import ErrorKindEnum
from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException


class GroupNotFoundException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_GROUP_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND


class GroupOwnerMustTransferException(CollaborationBusinessBaseException):
    """owner 退出 / 被移除前必须先转让。"""
    code = 'COLLABORATION_GROUP_OWNER_MUST_TRANSFER'
    kind = ErrorKindEnum.CONFLICT


class GroupNotDeletedException(CollaborationBusinessBaseException):
    """组未被解散，无需恢复。"""
    code = 'COLLABORATION_GROUP_NOT_DELETED'
    kind = ErrorKindEnum.CONFLICT


class GroupBatchLimitExceededException(CollaborationBusinessBaseException):
    """单次批量操作超过上限。"""
    code = 'COLLABORATION_GROUP_BATCH_LIMIT_EXCEEDED'
    kind = ErrorKindEnum.VALIDATION
