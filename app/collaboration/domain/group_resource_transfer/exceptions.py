from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class InvalidGroupResourceTransferException(CollaborationBusinessBaseException):
    """转移请求不合法（目标组等于源组等）。"""
    code = 'COLLABORATION_GROUP_RESOURCE_TRANSFER_INVALID'
    kind = ErrorKindEnum.VALIDATION


class InvalidGroupResourceTransferStateException(CollaborationBusinessBaseException):
    """当前状态不允许该转移操作。"""
    code = 'COLLABORATION_GROUP_RESOURCE_TRANSFER_INVALID_STATE'
    kind = ErrorKindEnum.CONFLICT
