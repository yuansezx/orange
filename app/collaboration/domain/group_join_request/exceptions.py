from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class InvalidGroupJoinRequestException(CollaborationBusinessBaseException):
    """入组申请不合法（如申请说明超长）。"""
    code = 'COLLABORATION_GROUP_JOIN_REQUEST_INVALID'
    kind = ErrorKindEnum.VALIDATION


class InvalidGroupJoinRequestStateException(CollaborationBusinessBaseException):
    """当前状态不允许该动作（如已终态后再审批 / 取消）。"""
    code = 'COLLABORATION_GROUP_JOIN_REQUEST_INVALID_STATE'
    kind = ErrorKindEnum.CONFLICT
