from app.core.exceptions import ErrorKindEnum
from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException


class CollaborationPermissionDeniedException(CollaborationBusinessBaseException):
    """功能权限或组内 capability 不足。"""
    code = 'COLLABORATION_PERMISSION_DENIED'
    kind = ErrorKindEnum.FORBIDDEN


class CollaborationUnauthenticatedException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_UNAUTHENTICATED'
    kind = ErrorKindEnum.UNAUTHENTICATED
