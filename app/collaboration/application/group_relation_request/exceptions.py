from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class GroupRelationRequestNotFoundException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_GROUP_RELATION_REQUEST_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND


class GroupRelationRequestInvalidatedException(CollaborationBusinessBaseException):
    """关系已存在 / 同组对其他请求已通过，本次审批失效。"""
    code = 'COLLABORATION_GROUP_RELATION_REQUEST_INVALIDATED'
    kind = ErrorKindEnum.CONFLICT
