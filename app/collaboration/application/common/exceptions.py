from app.core.exceptions import ErrorKindEnum
from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException


class CollaborationPermissionDeniedException(CollaborationBusinessBaseException):
    """功能权限或组内 capability 不足。"""
    code = 'COLLABORATION_PERMISSION_DENIED'
    kind = ErrorKindEnum.FORBIDDEN


class CollaborationUnauthenticatedException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_UNAUTHENTICATED'
    kind = ErrorKindEnum.UNAUTHENTICATED


class CollaborationSessionRequiredException(CollaborationBusinessBaseException):
    """该操作仅限交互式会话（管理侧敏感动作不接受 API Key）。"""
    code = 'COLLABORATION_SESSION_REQUIRED'
    kind = ErrorKindEnum.FORBIDDEN
