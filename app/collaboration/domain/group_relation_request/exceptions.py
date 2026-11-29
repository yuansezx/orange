from app.core.exceptions import ErrorKindEnum
from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException


class InvalidGroupRelationRequestException(CollaborationBusinessBaseException):
    """参与关系请求不合法（source 与 target 相同 / 退回未填原因）。"""
    code = 'COLLABORATION_GROUP_RELATION_REQUEST_INVALID'
    kind = ErrorKindEnum.VALIDATION


class InvalidGroupRelationRequestStateException(CollaborationBusinessBaseException):
    """当前状态不允许该动作（如已审批完成后再撤销 / 删除）。"""
    code = 'COLLABORATION_GROUP_RELATION_REQUEST_INVALID_STATE'
    kind = ErrorKindEnum.CONFLICT
