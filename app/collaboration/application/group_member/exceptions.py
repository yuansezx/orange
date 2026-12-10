from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class GroupMemberNotFoundException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_GROUP_MEMBER_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND


class GroupMemberAlreadyExistsException(CollaborationBusinessBaseException):
    code = 'COLLABORATION_GROUP_MEMBER_EXISTS'
    kind = ErrorKindEnum.CONFLICT


class GroupMemberIsOwnerException(CollaborationBusinessBaseException):
    """owner 隐式在组内、由 `Group.owner_*` 表达；不能作为成员行增删 / 改角色。"""
    code = 'COLLABORATION_GROUP_MEMBER_IS_OWNER'
    kind = ErrorKindEnum.CONFLICT
