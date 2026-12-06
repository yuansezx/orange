from app.core.exceptions import ErrorKindEnum
from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException


class GroupResourceShareNotFoundException(CollaborationBusinessBaseException):
    """共享记录不存在或已撤销。"""
    code = 'COLLABORATION_GROUP_RESOURCE_SHARE_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND


class InvalidGroupResourceShareTargetException(CollaborationBusinessBaseException):
    """共享目标不合法（用户不存在 / 目标组不可接收 / 共享给归属组自己）。"""
    code = 'COLLABORATION_GROUP_RESOURCE_SHARE_TARGET_INVALID'
    kind = ErrorKindEnum.VALIDATION


class GroupResourceShareConflictException(CollaborationBusinessBaseException):
    """并发创建同一共享记录冲突。"""
    code = 'COLLABORATION_GROUP_RESOURCE_SHARE_CONFLICT'
    kind = ErrorKindEnum.CONFLICT
