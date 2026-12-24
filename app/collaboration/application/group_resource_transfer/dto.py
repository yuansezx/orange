from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.collaboration.application.common.dto import OperatorIn
from app.collaboration.application.group_resource_transfer.enums import (
    GroupResourceTransferActionEnum,
    GroupResourceTransferViewEnum,
)
from app.collaboration.domain.group_resource_transfer.entities import (
    GroupResourceTransfer,
)
from app.collaboration.domain.group_resource_transfer.enums import (
    GroupResourceTransferStatusEnum,
)
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupResourceTransferId,
)
from app.contracts.iam import UserId
from app.core.application.dto import RequestMeta


class InitiateGroupResourceTransferIn(BaseModel):
    module_code: str
    resource_type: str
    resource_id: UUID
    target_group_id: GroupId
    description: str | None = None
    operator: OperatorIn
    request_meta: RequestMeta | None = None


class DecideGroupResourceTransferIn(BaseModel):
    request_id: GroupResourceTransferId
    action: GroupResourceTransferActionEnum
    reason: str | None = None
    operator: OperatorIn
    request_meta: RequestMeta | None = None


class GetGroupResourceTransferRequestsIn(BaseModel):
    module_code: str | None = None
    view: GroupResourceTransferViewEnum = GroupResourceTransferViewEnum.ALL
    operator: OperatorIn


class GroupResourceTransferOut(BaseModel):
    id: GroupResourceTransferId
    module_code: str
    resource_type: str
    resource_id: UUID
    source_group_id: GroupId
    target_group_id: GroupId
    status: GroupResourceTransferStatusEnum
    description: str | None = None
    invalid_reason: str | None = None
    resolved_at: datetime | None = None
    resolved_by: UserId | None = None
    created_at: datetime
    created_by: UserId
    updated_at: datetime | None = None

    @classmethod
    def from_domain(cls, request: GroupResourceTransfer
                    ) -> 'GroupResourceTransferOut':
        return cls(
            id=request.id,
            module_code=request.module_code,
            resource_type=request.resource_type,
            resource_id=request.resource_id,
            source_group_id=request.source_group_id,
            target_group_id=request.target_group_id,
            status=request.status,
            description=request.description,
            invalid_reason=request.invalid_reason,
            resolved_at=request.resolved_at,
            resolved_by=request.resolved_by,
            created_at=request.created_at,
            created_by=request.created_by,
            updated_at=request.updated_at,
        )
