from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class GroupJoinRequestNotFoundException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_GROUP_JOIN_REQUEST_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND


class GroupJoinRequestInvalidatedException(CollaborationBusinessBaseException):
    """本次审批失效（用户已是成员 / 组已归档）。"""
    code = 'COLLABORATION_GROUP_JOIN_REQUEST_INVALIDATED'
    kind = ErrorKindEnum.CONFLICT
