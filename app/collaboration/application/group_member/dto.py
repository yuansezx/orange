from datetime import datetime

from pydantic import BaseModel

from app.collaboration.application.common.dto import GroupOwnerOut, UserRefOut
from app.collaboration.domain.group_member.entities import GroupMember
from app.collaboration.domain.shared.enums import (
    GroupMemberRoleEnum,
    GroupRoleEnum,
)
from app.collaboration.domain.shared.value_objects import GroupId, GroupMemberId
from app.contracts.iam import UserId


class AddGroupMemberIn(BaseModel):
    user_id: UserId
    role: GroupMemberRoleEnum = GroupMemberRoleEnum.MEMBER


class ChangeGroupMemberRoleIn(BaseModel):
    user_id: UserId
    role: GroupMemberRoleEnum


class GroupMemberOut(BaseModel):
    id: GroupMemberId
    group_id: GroupId
    user_id: UserId
    role: GroupRoleEnum
    user: UserRefOut | None = None
    created_at: datetime
    updated_at: datetime | None = None

    @classmethod
    def from_domain(cls, member: GroupMember, *,
                    user: UserRefOut | None = None) -> 'GroupMemberOut':
        return cls(
            id=member.id,
            group_id=member.group_id,
            user_id=member.user_id,
            role=member.role,
            user=user,
            created_at=member.created_at,
            updated_at=member.updated_at,
        )


class GroupMemberListOut(BaseModel):
    """组成员列表：owner 独立展示（user owner 不在直接成员行里）。"""
    group_id: GroupId
    owner: GroupOwnerOut
    members: list[GroupMemberOut]
