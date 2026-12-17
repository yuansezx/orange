from uuid import UUID

from pydantic import BaseModel

from app.collaboration.domain.shared.enums import GroupOwnerKindEnum
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import AuthMethodEnum


class OperatorIn(BaseModel):
    """跨模块调用时的操作人上下文（裸值；模块从自己的认证结果映射）。"""
    user_id: UUID
    is_super_admin: bool = False
    auth_method: AuthMethodEnum | None = None
    api_key_id: UUID | None = None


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
