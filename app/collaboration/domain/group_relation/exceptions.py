from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class InvalidGroupRelationException(CollaborationBusinessBaseException):
    """参与关系不合法（source 与 target 相同）。"""
    code = 'COLLABORATION_GROUP_RELATION_INVALID'
    kind = ErrorKindEnum.VALIDATION
