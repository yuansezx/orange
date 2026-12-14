from uuid import UUID

from pydantic import BaseModel

from app.collaboration.application.common.enums import AuthMethodEnum, UserTypeEnum
from app.collaboration.domain.shared.enums import GroupOwnerKindEnum
from app.collaboration.domain.shared.value_objects import GroupId


def _group_codes(group: str | tuple[str, ...]) -> tuple[str, ...]:
    return (group,) if isinstance(group, str) else group


class AuthContext(BaseModel):
    """单次认证来源（iam `AuthContext` 的本地镜像）；不落用户快照，仅供审计/策略。"""
    method: AuthMethodEnum
    api_key_id: UUID | None = None


class OperatorIn(BaseModel):
    """跨模块调用时的操作人上下文（裸值；模块从自己的认证结果映射）。"""
    user_id: UUID
    is_super_admin: bool = False
    auth_method: AuthMethodEnum | None = None
    api_key_id: UUID | None = None


class CurrentUser(BaseModel):
    """认证后的当前用户（由 iam 的 token → 用户能力映射而来）。

    功能权限判断在本地完成（分布式模型：iam 只发身份与权限快照）。
    collaboration 的组内能力不在此对象里——由 ReBAC 引擎按「用户 × 组」判定。
    """
    user_id: UUID
    username: str
    nickname: str
    user_type: UserTypeEnum
    permission_codes: frozenset[str] = frozenset()
    auth: AuthContext | None = None

    def has_permission(self, *groups: str | tuple[str, ...]) -> bool:
        """DNF：参数之间「或」，元组内「与」；超管恒真；无要求（空参）恒真。"""
        if self.user_type is UserTypeEnum.SUPER_ADMIN or not groups:
            return True
        granted = set(self.permission_codes)
        return any(
            all(code in granted for code in _group_codes(group)) for group in groups
        )


class UserRefOut(BaseModel):
    """用户展示引用（跨模块只传裸 UUID）。"""
    id: UUID
    username: str
    nickname: str
    avatar_url: str | None = None


class GroupRefOut(BaseModel):
    id: GroupId
    name: str


class GroupOwnerOut(BaseModel):
    """组 owner 的展示引用（user 或 group，二选一）。"""
    kind: GroupOwnerKindEnum
    id: UUID
    name: str | None = None
    avatar_url: str | None = None
