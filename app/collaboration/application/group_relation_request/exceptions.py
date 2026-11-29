from app.core.exceptions import ErrorKindEnum
from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException


class GroupRelationRequestNotFoundException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_GROUP_RELATION_REQUEST_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND


class GroupRelationRequestAlreadyExistsException(CollaborationBusinessBaseException):
    """同一 (source, target) 已有活跃请求。"""
    code = 'COLLABORATION_GROUP_RELATION_REQUEST_EXISTS'
    kind = ErrorKindEnum.CONFLICT
