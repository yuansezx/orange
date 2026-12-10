from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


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


class CollaborationSuperAdminNotFoundException(CollaborationBusinessBaseException):
    """用户彻底删除后的组 owner 无人可接，且平台超管不存在（部署异常）。"""
    code = 'COLLABORATION_SUPER_ADMIN_NOT_FOUND'
    kind = ErrorKindEnum.CONFLICT
