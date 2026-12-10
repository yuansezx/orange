from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class GroupResourceTransferNotFoundException(CollaborationBusinessBaseException):
    """转移请求不存在。"""
    code = 'COLLABORATION_GROUP_RESOURCE_TRANSFER_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND


class GroupResourceTransferInvalidatedException(CollaborationBusinessBaseException):
    """审批时资源已删 / 已换组 / 目标组不可转移，本次请求置为失效。"""
    code = 'COLLABORATION_GROUP_RESOURCE_TRANSFER_INVALIDATED'
    kind = ErrorKindEnum.CONFLICT
