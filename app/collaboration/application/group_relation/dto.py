from datetime import datetime

from pydantic import BaseModel

from app.collaboration.application.common.dto import GroupRefOut
from app.collaboration.domain.group_relation.entities import GroupRelation
from app.collaboration.domain.shared.enums import GroupRelationRoleEnum
from app.collaboration.domain.shared.value_objects import GroupId, GroupRelationId


class AddGroupRelationIn(BaseModel):
    target_group_id: GroupId
    role: GroupRelationRoleEnum


class ChangeGroupRelationRoleIn(BaseModel):
    role: GroupRelationRoleEnum


class GroupRelationOut(BaseModel):
    id: GroupRelationId
    source_group_id: GroupId
    target_group_id: GroupId
    role: GroupRelationRoleEnum
    source: GroupRefOut | None = None
    target: GroupRefOut | None = None
    created_at: datetime
    updated_at: datetime | None = None

    @classmethod
    def from_domain(cls, relation: GroupRelation, *,
                    source: GroupRefOut | None = None,
                    target: GroupRefOut | None = None) -> 'GroupRelationOut':
        return cls(
            id=relation.id,
            source_group_id=relation.source_group_id,
            target_group_id=relation.target_group_id,
            role=relation.role,
            source=source,
            target=target,
            created_at=relation.created_at,
            updated_at=relation.updated_at,
        )
