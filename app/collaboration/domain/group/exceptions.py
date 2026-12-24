from app.collaboration.domain.shared.exceptions import CollaborationBusinessBaseException
from app.core.exceptions import ErrorKindEnum


class InvalidGroupNameException(CollaborationBusinessBaseException):
    """组名不合法（空 / 超长）。"""
    code = 'COLLABORATION_GROUP_NAME_INVALID'
    kind = ErrorKindEnum.VALIDATION


class InvalidGroupStateException(CollaborationBusinessBaseException):
    """当前组状态不允许该操作（归档 / 已删除 / 状态迁移不成立）。"""
    code = 'COLLABORATION_GROUP_INVALID_STATE'
    kind = ErrorKindEnum.CONFLICT


class GroupOwnerCycleException(CollaborationBusinessBaseException):
    """owner 图出现环（含 group 自持有）。"""
    code = 'COLLABORATION_GROUP_OWNER_CYCLE'
    kind = ErrorKindEnum.CONFLICT


class GroupOwnerTargetNotFoundException(CollaborationBusinessBaseException):
    """要设为 owner 的 group 不存在（或已删）。"""
    code = 'COLLABORATION_GROUP_OWNER_TARGET_NOT_FOUND'
    kind = ErrorKindEnum.NOT_FOUND


class GroupOwnerTargetNotMemberException(CollaborationBusinessBaseException):
    """转让 owner 给用户时，目标用户必须是该组的直接成员。"""
    code = 'COLLABORATION_GROUP_OWNER_TARGET_NOT_MEMBER'
    kind = ErrorKindEnum.CONFLICT


class GroupHasOwnedGroupsException(CollaborationBusinessBaseException):
    """该组仍 owner 着其他组：解散前必须先转让。"""
    code = 'COLLABORATION_GROUP_HAS_OWNED_GROUPS'
    kind = ErrorKindEnum.CONFLICT


class GroupJoinDisabledException(CollaborationBusinessBaseException):
    """该组未开放加入（`join_mode = disabled`）。"""
    code = 'COLLABORATION_GROUP_JOIN_DISABLED'
    kind = ErrorKindEnum.CONFLICT


class GroupPermissionDeniedException(CollaborationBusinessBaseException):
    """当前角色不具备该 capability（组内授权；与 iam 功能权限码无关）。"""
    code = 'COLLABORATION_GROUP_PERMISSION_DENIED'
    kind = ErrorKindEnum.FORBIDDEN
