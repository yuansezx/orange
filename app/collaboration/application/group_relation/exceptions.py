from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class GroupRelationNotFoundException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_GROUP_RELATION_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND


class GroupRelationAlreadyExistsException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_GROUP_RELATION_EXISTS'
    kind = ErrorKindEnum.CONFLICT
