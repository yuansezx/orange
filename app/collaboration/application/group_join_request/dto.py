from datetime import datetime

from pydantic import BaseModel, Field

from app.collaboration.application.common.dto import (
    GroupOwnerOut,
    GroupRefOut,
    UserRefOut,
)
from app.collaboration.application.group_join_request.enums import (
    JoinGroupOutcomeEnum,
)
from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group_join_request.entities import GroupJoinRequest
from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.collaboration.domain.shared.enums import (
    GroupJoinModeEnum,
    GroupStatusEnum,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupJoinRequestId,
)
from app.contracts.iam import UserId


class DiscoverGroupsIn(BaseModel):
    """发现协作组列表查询（空关键词 = 分页浏览全部可发现组）。"""
    keyword: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class GroupPreviewOut(BaseModel):
    """组的公开精简信息（发现列表 / `preview` 共用）。"""
    id: GroupId
    name: str
    description: str | None = None
    owner: GroupOwnerOut
    status: GroupStatusEnum
    member_count: int
    join_mode: GroupJoinModeEnum
    is_member: bool = False
    has_pending_request: bool = False

    @classmethod
    def from_domain(cls, group: Group, *, owner: GroupOwnerOut,
                    member_count: int, is_member: bool,
                    has_pending_request: bool) -> 'GroupPreviewOut':
        return cls(
            id=group.id,
            name=group.name,
            description=group.description,
            owner=owner,
            status=group.status,
            member_count=member_count,
            join_mode=group.join_mode,
            is_member=is_member,
            has_pending_request=has_pending_request,
        )


class JoinGroupIn(BaseModel):
    message: str | None = None


class GetJoinRequestsIn(BaseModel):
    """入组申请列表查询（不传 status = 全部）。"""
    status: GroupJoinRequestStatusEnum | None = None


class GroupJoinRequestOut(BaseModel):
    id: GroupJoinRequestId
    group_id: GroupId
    group: GroupRefOut | None = None
    user_id: UserId
    applicant: UserRefOut | None = None
    message: str | None = None
    status: GroupJoinRequestStatusEnum
    invalid_reason: str | None = None
    resolved_at: datetime | None = None
    resolved_by: UserId | None = None
    created_at: datetime
    updated_at: datetime | None = None

    @classmethod
    def from_domain(cls, request: GroupJoinRequest, *,
                    group: GroupRefOut | None = None,
                    applicant: UserRefOut | None = None) -> 'GroupJoinRequestOut':
        return cls(
            id=request.id,
            group_id=request.group_id,
            group=group,
            user_id=request.user_id,
            applicant=applicant,
            message=request.message,
            status=request.status,
            invalid_reason=request.invalid_reason,
            resolved_at=request.resolved_at,
            resolved_by=request.resolved_by,
            created_at=request.created_at,
            updated_at=request.updated_at,
        )


class JoinGroupOut(BaseModel):
    status: JoinGroupOutcomeEnum
    request: GroupJoinRequestOut | None = None
