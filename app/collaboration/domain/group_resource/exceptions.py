from app.core.exceptions import ErrorKindEnum
from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException


class InvalidGroupResourceException(CollaborationBusinessBaseException):
    """组资源索引字段不合法（module_code / resource_type / 名称）。"""
    code = 'COLLABORATION_GROUP_RESOURCE_INVALID'
    kind = ErrorKindEnum.VALIDATION
