from app.core.exceptions import ErrorKindEnum
from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException


class GroupRelationNotFoundException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_GROUP_RELATION_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND


class GroupRelationAlreadyExistsException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_GROUP_RELATION_EXISTS'
    kind = ErrorKindEnum.CONFLICT
