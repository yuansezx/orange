import ast
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.collaboration.domain.group.enums import (
    GroupCapabilityEnum as ProviderCapabilityEnum,
)
from app.collaboration.domain.group_resource.enums import (
    ResourcePermissionEnum as ProviderResourcePermissionEnum,
)
from app.collaboration.domain.group_resource_share.enums import (
    ResourceShareTargetKindEnum as ProviderShareTargetKindEnum,
)
from app.collaboration.domain.shared.enums import (
    GroupRoleEnum as ProviderRoleEnum,
    GroupStatusEnum as ProviderStatusEnum,
    GroupVisibilityEnum as ProviderVisibilityEnum,
)
from app.collaboration.interface.python.group.schemas import (
    GroupRefResp,
    GroupRoleItemResp,
    GroupScopeResp,
)
from app.collaboration.interface.python.group_resource.schemas import (
    ResourceShareResp,
)
from app.contracts.collaboration import (
    GroupCapabilityEnum,
    GroupId,
    GroupRef,
    GroupRoleEntry,
    GroupRoleEnum,
    GroupScope,
    GroupStatusEnum,
    GroupVisibilityEnum,
    ResourcePermissionEnum,
    ResourceShare,
    ResourceShareId,
    ResourceShareTargetKindEnum,
)
from app.contracts.iam import UserId


def _values(enum_cls) -> set[str]:
    return {member.value for member in enum_cls}


def test_enum_values_match_provider() -> None:
    assert _values(GroupCapabilityEnum) == _values(ProviderCapabilityEnum)
    assert _values(ResourcePermissionEnum) == _values(ProviderResourcePermissionEnum)
    assert _values(GroupRoleEnum) == _values(ProviderRoleEnum)
    assert _values(GroupStatusEnum) == _values(ProviderStatusEnum)
    assert _values(GroupVisibilityEnum) == _values(ProviderVisibilityEnum)
    assert _values(ResourceShareTargetKindEnum) == _values(ProviderShareTargetKindEnum)


def test_group_ref_maps_from_provider_response() -> None:
    group_id = uuid4()
    resp = GroupRefResp(id=group_id, name='g1', status='active', deleted=False)

    ref = GroupRef.model_validate(resp.model_dump())

    assert isinstance(ref.id, GroupId)
    assert ref.id.value == group_id
    assert ref.name == 'g1'
    assert ref.status is GroupStatusEnum.ACTIVE
    assert ref.deleted is False


def test_group_scope_maps_from_provider_response() -> None:
    user_id, group1, group2 = uuid4(), uuid4(), uuid4()
    resp = GroupScopeResp(
        user_id=user_id,
        direct_group_ids=frozenset({group1}),
        effective_group_ids=frozenset({group1, group2}),
        governance_group_ids=frozenset({group1}),
        participant_group_ids=frozenset({group1, group2}),
        roles=[
            GroupRoleItemResp(group_id=group1, role='owner'),
            GroupRoleItemResp(group_id=group2, role='member'),
        ],
    )

    scope = GroupScope.model_validate(resp.model_dump())

    assert isinstance(scope.user_id, UserId)
    assert scope.user_id.value == user_id
    assert scope.direct_group_ids == frozenset({GroupId(group1)})
    assert scope.effective_group_ids == frozenset({GroupId(group1), GroupId(group2)})
    assert scope.governance_group_ids == frozenset({GroupId(group1)})
    assert scope.participant_group_ids == frozenset({GroupId(group1), GroupId(group2)})
    assert scope.roles == [
        GroupRoleEntry(group_id=GroupId(group1), role=GroupRoleEnum.OWNER),
        GroupRoleEntry(group_id=GroupId(group2), role=GroupRoleEnum.MEMBER),
    ]


def test_resource_share_maps_from_provider_response() -> None:
    share_id, resource_id, target_id, creator_id = (
        uuid4(), uuid4(), uuid4(), uuid4())
    created_at = datetime.now(UTC)
    resp = ResourceShareResp(
        id=share_id,
        module_code='tools',
        resource_type='task',
        resource_id=resource_id,
        target_kind='group',
        target_id=target_id,
        created_at=created_at,
        created_by=creator_id,
    )

    share = ResourceShare.model_validate(resp.model_dump())

    assert isinstance(share.id, ResourceShareId)
    assert share.id.value == share_id
    assert isinstance(share.target_kind, ResourceShareTargetKindEnum)
    assert share.target_kind is ResourceShareTargetKindEnum.GROUP
    assert share.resource_id == resource_id
    assert share.target_id == target_id
    assert isinstance(share.created_by, UserId)
    assert share.created_by.value == creator_id


def test_contract_has_no_provider_or_infra_imports() -> None:
    root = Path(__file__).resolve().parents[2] / 'app' / 'contracts' / 'collaboration'
    forbidden = ('app.collaboration', 'app.iam', 'fastapi', 'tortoise', 'redis')
    for path in root.rglob('*.py'):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                imported = [node.module or '']
            else:
                continue
            for name in imported:
                for prefix in forbidden:
                    assert not (name == prefix or name.startswith(f'{prefix}.')), (
                        f'{path} imports forbidden module {name}')
