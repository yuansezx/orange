from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class GroupResourceNotFoundException(CollaborationBusinessBaseException):
    """资源索引不存在或已移除。"""
    code = 'COLLABORATION_GROUP_RESOURCE_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND
