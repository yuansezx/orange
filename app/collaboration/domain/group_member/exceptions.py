from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class InvalidGroupMemberRoleException(CollaborationBusinessBaseException):
    """直接成员只能授予 manager / member；owner 由 `group.owner_*` 表达。"""
    code = 'COLLABORATION_GROUP_MEMBER_ROLE_INVALID'
    kind = ErrorKindEnum.VALIDATION
