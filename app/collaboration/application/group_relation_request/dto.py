from datetime import datetime

from pydantic import BaseModel

from app.collaboration.application.common.dto import GroupRefOut, UserRefOut
from app.collaboration.domain.group_relation_request.entities import GroupRelationRequest
from app.collaboration.domain.group_relation_request.enums import (
    GroupRelationRequestDirectionEnum,
    GroupRelationRequestStatusEnum,
)
from app.collaboration.domain.shared.enums import GroupRelationRoleEnum
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupRelationRequestId,
)
from app.contracts.iam import UserId


class CreateGroupRelationRequestIn(BaseModel):
    source_group_id: GroupId
    target_group_id: GroupId
    direction: GroupRelationRequestDirectionEnum
    proposed_role: GroupRelationRoleEnum
    description: str | None = None


class ChangeGroupRelationRequestIn(BaseModel):
    """发起侧修改材料（退回后重提前 / pending 时均可改）。"""
    description: str | None = None
    proposed_role: GroupRelationRoleEnum


class ReturnGroupRelationRequestIn(BaseModel):
    reason: str


class AcceptGroupRelationRequestIn(BaseModel):
    """审批通过；`granted_role` 为空时沿用 proposed_role（最终角色由审批侧定）。"""
    granted_role: GroupRelationRoleEnum | None = None


class GroupRelationRequestOut(BaseModel):
    id: GroupRelationRequestId
    source_group_id: GroupId
    target_group_id: GroupId
    source: GroupRefOut | None = None
    target: GroupRefOut | None = None
    direction: GroupRelationRequestDirectionEnum
    initiator_group_id: GroupId
    approver_group_id: GroupId
    proposed_role: GroupRelationRoleEnum
    description: str | None = None
    status: GroupRelationRequestStatusEnum
    auto_approved: bool = False
    return_reason: str | None = None
    returned_at: datetime | None = None
    returned_by: UserId | None = None
    invalid_reason: str | None = None
    resolved_at: datetime | None = None
    resolved_by: UserId | None = None
    requested_by: UserId
    requester: UserRefOut | None = None
    created_at: datetime
    updated_at: datetime | None = None
    deleted_at: datetime | None = None

    @classmethod
    def from_domain(cls, request: GroupRelationRequest, *,
                    source: GroupRefOut | None = None,
                    target: GroupRefOut | None = None,
                    requester: UserRefOut | None = None) -> 'GroupRelationRequestOut':
        if request.direction is GroupRelationRequestDirectionEnum.INVITE:
            initiator_id, approver_id = request.target_group_id, request.source_group_id
        else:
            initiator_id, approver_id = request.source_group_id, request.target_group_id
        return cls(
            id=request.id,
            source_group_id=request.source_group_id,
            target_group_id=request.target_group_id,
            source=source,
            target=target,
            direction=request.direction,
            initiator_group_id=initiator_id,
            approver_group_id=approver_id,
            proposed_role=request.proposed_role,
            description=request.description,
            status=request.status,
            auto_approved=request.auto_approved,
            return_reason=request.return_reason,
            returned_at=request.returned_at,
            returned_by=request.returned_by,
            invalid_reason=request.invalid_reason,
            resolved_at=request.resolved_at,
            resolved_by=request.resolved_by,
            requested_by=request.created_by,
            requester=requester,
            created_at=request.created_at,
            updated_at=request.updated_at,
            deleted_at=request.deleted_at,
        )
