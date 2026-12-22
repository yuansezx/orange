from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.collaboration.application.common.dto import UserRefOut
from app.collaboration.application.common.exceptions import (
    CollaborationPermissionDeniedException,
)
from app.collaboration.application.common.services import (
    GroupOwnerRefService,
    GroupRefService,
    UserRefService,
)
from app.collaboration.application.group.dto import UpdateGroupAccessPolicyIn
from app.collaboration.application.group.exceptions import GroupNotFoundException
from app.collaboration.application.group.services import GroupApplicationService
from app.collaboration.application.group_join_request.dto import (
    DiscoverGroupsIn,
    GetJoinRequestsIn,
    JoinGroupIn,
)
from app.collaboration.application.group_join_request.enums import (
    JoinGroupOutcomeEnum,
)
from app.collaboration.application.group_join_request.exceptions import (
    GroupJoinRequestInvalidatedException,
)
from app.collaboration.application.group_join_request.services import (
    GroupJoinRequestApplicationService,
)
from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group.exceptions import (
    GroupJoinDisabledException,
    InvalidGroupStateException,
)
from app.collaboration.domain.group_join_request.entities import GroupJoinRequest
from app.collaboration.domain.group_join_request.enums import (
    GroupJoinRequestStatusEnum,
)
from app.collaboration.domain.group_member.entities import GroupMember
from app.collaboration.domain.group_member.events import GroupMemberChanged
from app.collaboration.domain.shared.enums import (
    GroupJoinModeEnum,
    GroupRoleEnum,
    GroupStatusEnum,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import CurrentUser, UserId
from app.core.exceptions import UniqueConstraintException
from app.core.utils.schemas import PageResult
from tests.factories import make_group
from tests.fakes import (
    FakeAuditLogWriter,
    FakeEventBus,
    fake_transaction,
)


def _current_user(user_id: UserId | None = None, username: str = 'user') -> CurrentUser:
    return CurrentUser.model_validate({
        'user_id': str(user_id.value if user_id else uuid4()),
        'username': username,
        'nickname': username,
        'user_type': 'super_admin',
        'data_scope_spec': {'kind': 'all'},
        'dept': None,
    })


class _FakeDirectory:
    def __init__(self, users: list[UserRefOut]) -> None:
        self.users = {user.id: user for user in users}

    async def get_users(self, user_ids: list[UserId]) -> list[UserRefOut]:
        return [self.users[user_id] for user_id in user_ids
                if user_id in self.users]


class _MemoryGroupRepo:
    def __init__(self, groups: list[Group]) -> None:
        self.groups = {group.id: group for group in groups}

    async def get(self, group_id: GroupId, *,
                  include_deleted: bool = False) -> Group | None:
        group = self.groups.get(group_id)
        if group is None or (group.is_deleted and not include_deleted):
            return None
        return group

    async def get_by_ids(self, group_ids: list[GroupId], *,
                         include_deleted: bool = False) -> list[Group]:
        return [
            group for group_id in group_ids
            if (group := self.groups.get(group_id)) is not None
            and (include_deleted or not group.is_deleted)
        ]

    async def update(self, group: Group) -> Group:
        self.groups[group.id] = group
        return group

    async def search(self, search_by, page_size: int, page: int) -> PageResult[Group]:
        items = [group for group in self.groups.values() if not group.is_deleted]
        if search_by.status is not None:
            items = [group for group in items if group.status is search_by.status]
        if search_by.searchable is not None:
            items = [group for group in items
                     if group.searchable is search_by.searchable]
        if search_by.keyword:
            keyword = search_by.keyword.lower()
            items = [
                group for group in items
                if keyword in group.name.lower()
                or (group.description and keyword in group.description.lower())
            ]
        start = (page - 1) * page_size
        return PageResult(
            page=page, page_size=page_size, total=len(items),
            data=items[start:start + page_size],
        )


class _MemoryMemberRepo:
    def __init__(self) -> None:
        self.members: dict[tuple[GroupId, UserId], GroupMember] = {}

    async def get_by_group_and_user(self, group_id: GroupId, user_id: UserId, *,
                                    include_deleted: bool = False
                                    ) -> GroupMember | None:
        member = self.members.get((group_id, user_id))
        if member is None or (member.is_deleted and not include_deleted):
            return None
        return member

    async def get_by_user_id(self, user_id: UserId, *,
                             include_deleted: bool = False) -> list[GroupMember]:
        return [
            member for (_, member_user), member in self.members.items()
            if member_user == user_id
            and (include_deleted or not member.is_deleted)
        ]

    async def get_by_group_id(self, group_id: GroupId, *,
                              include_deleted: bool = False) -> list[GroupMember]:
        return [
            member for (member_group, _), member in self.members.items()
            if member_group == group_id
            and (include_deleted or not member.is_deleted)
        ]

    async def create(self, member: GroupMember) -> GroupMember:
        key = (member.group_id, member.user_id)
        if key in self.members:
            raise UniqueConstraintException('成员唯一约束冲突')
        self.members[key] = member
        return member

    async def update(self, member: GroupMember) -> GroupMember:
        self.members[(member.group_id, member.user_id)] = member
        return member

    async def count_by_group_ids(self, group_ids) -> dict[GroupId, int]:
        counts: dict[GroupId, int] = {}
        for member in self.members.values():
            if member.group_id in group_ids and not member.is_deleted:
                counts[member.group_id] = counts.get(member.group_id, 0) + 1
        return counts


class _MemoryJoinRequestRepo:
    def __init__(self) -> None:
        self.requests: dict = {}

    async def get(self, request_id, *, include_deleted: bool = False):
        request = self.requests.get(request_id)
        if request is None or (request.is_deleted and not include_deleted):
            return None
        return request

    async def create(self, request: GroupJoinRequest) -> GroupJoinRequest:
        if request.active_key is not None:
            existing = self.requests.get(request.id)
            duplicate = any(
                other.active_key == request.active_key
                for other in self.requests.values())
            if duplicate and existing is None:
                raise UniqueConstraintException('活跃唯一约束冲突')
        self.requests[request.id] = request
        return request

    async def update(self, request: GroupJoinRequest) -> GroupJoinRequest:
        self.requests[request.id] = request
        return request

    async def hard_delete(self, entity_ids) -> int:
        ids = entity_ids if isinstance(entity_ids, list) else [entity_ids]
        for request_id in ids:
            self.requests.pop(request_id, None)
        return len(ids)

    def _filter(self, *, group_id=None, user_id=None, group_ids=None,
                status=None, include_deleted=False):
        items = [
            request for request in self.requests.values()
            if (include_deleted or not request.is_deleted)
            and (group_id is None or request.group_id == group_id)
            and (user_id is None or request.user_id == user_id)
            and (group_ids is None or request.group_id in group_ids)
            and (status is None or request.status is status)
        ]
        return sorted(items, key=lambda request: request.created_at, reverse=True)

    async def get_by_group(self, group_id, *, status=None, include_deleted=False):
        return self._filter(
            group_id=group_id, status=status, include_deleted=include_deleted)

    async def get_by_group_and_user(self, group_id, user_id, *, status=None,
                                    include_deleted=False):
        return self._filter(
            group_id=group_id, user_id=user_id, status=status,
            include_deleted=include_deleted)

    async def get_by_user(self, user_id, *, status=None, include_deleted=False):
        return self._filter(
            user_id=user_id, status=status, include_deleted=include_deleted)

    async def get_by_group_ids_and_user(self, group_ids, user_id, *, status=None):
        return self._filter(
            group_ids=set(group_ids), user_id=user_id, status=status)


class _FakeAccess:
    def __init__(self, group_repo: _MemoryGroupRepo,
                 capabilities: set[GroupCapabilityEnum] | None = None) -> None:
        self.group_repo = group_repo
        self.capabilities = set(capabilities or ())

    async def load(self, group_id: GroupId) -> Group:
        group = await self.group_repo.get(group_id)
        if group is None:
            raise GroupNotFoundException('组不存在或已解散')
        return group

    async def can(self, current_user, group_id,
                  capability: GroupCapabilityEnum) -> bool:
        return capability in self.capabilities

    async def require(self, current_user, group_id,
                      capability: GroupCapabilityEnum) -> None:
        if capability not in self.capabilities:
            raise CollaborationPermissionDeniedException('组内权限不足')

    async def resolve_role(self, current_user, group_id) -> GroupRoleEnum | None:
        if GroupCapabilityEnum.GROUP_MANAGE_ACCESS in self.capabilities:
            return GroupRoleEnum.OWNER
        return None


def _build(groups: list[Group], *,
           capabilities: set[GroupCapabilityEnum] | None = None,
           users: list[UserRefOut] | None = None,
           members: list[GroupMember] | None = None,
           join_requests: list[GroupJoinRequest] | None = None):
    group_repo = _MemoryGroupRepo(groups)
    member_repo = _MemoryMemberRepo()
    for member in members or []:
        member_repo.members[(member.group_id, member.user_id)] = member
    join_repo = _MemoryJoinRequestRepo()
    for request in join_requests or []:
        join_repo.requests[request.id] = request
    directory = _FakeDirectory(users or [])
    user_refs = UserRefService(directory)
    access = _FakeAccess(group_repo, capabilities)
    event_bus = FakeEventBus()
    audit = FakeAuditLogWriter()
    owner_refs = GroupOwnerRefService(group_repo, user_refs)
    service = GroupJoinRequestApplicationService(
        in_transaction=fake_transaction,
        group_repo=group_repo,
        member_repo=member_repo,
        join_request_repo=join_repo,
        access=access,
        event_bus=event_bus,
        group_refs=GroupRefService(group_repo),
        user_refs=user_refs,
        owner_refs=owner_refs,
        audit_log_writer=audit,
    )
    return SimpleNamespace(
        service=service, group_repo=group_repo, member_repo=member_repo,
        join_repo=join_repo, access=access, event_bus=event_bus, audit=audit,
        owner_refs=owner_refs,
    )


def _member(group_id: GroupId, user_id: UserId,
            role: GroupRoleEnum = GroupRoleEnum.MEMBER) -> GroupMember:
    return GroupMember.create(
        group_id=group_id, user_id=user_id, role=role,
        created_by=user_id)


def _pending(group_id: GroupId, user_id: UserId) -> GroupJoinRequest:
    return GroupJoinRequest.create(
        group_id=group_id, user_id=user_id, message='想加入',
        created_by=user_id)


async def test_discover_returns_only_searchable_active_groups() -> None:
    user = _current_user()
    owner_id = UserId(uuid4())
    discoverable = make_group(
        name='Alpha', description='可发现', searchable=True,
        join_mode=GroupJoinModeEnum.APPROVAL, owner_id=owner_id.value)
    private = make_group(name='Alpha Private')
    archived = make_group(
        name='Alpha Archived', searchable=True, status=GroupStatusEnum.ARCHIVED)
    pending = _pending(discoverable.id, user.user_id)
    env = _build(
        [discoverable, private, archived],
        users=[
            UserRefOut(id=owner_id, username='owner', nickname='群主'),
            UserRefOut(id=user.user_id, username='user', nickname='用户'),
        ],
        members=[_member(discoverable.id, user.user_id)],
        join_requests=[pending],
    )

    page = await env.service.discover_groups(
        DiscoverGroupsIn(keyword='alpha'), user)

    assert page.total == 1
    item = page.data[0]
    assert item.id == discoverable.id
    assert item.owner.name == '群主'
    # 直接成员 1 + 隐式 user owner 1
    assert item.member_count == 2
    assert item.is_member is True
    assert item.has_pending_request is True
    assert item.join_mode is GroupJoinModeEnum.APPROVAL


async def test_discover_empty_keyword_lists_all_searchable_groups() -> None:
    user = _current_user()
    first = make_group(name='A', searchable=True)
    second = make_group(name='B', searchable=True)
    other = make_group(name='C')
    env = _build([first, second, other])

    page = await env.service.discover_groups(DiscoverGroupsIn(), user)
    assert page.total == 2
    assert {item.id for item in page.data} == {first.id, second.id}


async def test_preview_hides_private_group_from_non_members() -> None:
    user = _current_user()
    group = make_group(name='Private')
    env = _build([group])

    with pytest.raises(GroupNotFoundException):
        await env.service.get_group_preview(group.id, user)

    env.access.capabilities.add(GroupCapabilityEnum.GROUP_VIEW)
    preview = await env.service.get_group_preview(group.id, user)
    assert preview.name == 'Private'
    assert preview.is_member is False


async def test_preview_exposes_unlisted_joinable_group() -> None:
    user = _current_user()
    group = make_group(
        name='LinkOnly', searchable=False, join_mode=GroupJoinModeEnum.DIRECT)
    env = _build([group])

    preview = await env.service.get_group_preview(group.id, user)
    assert preview.name == 'LinkOnly'
    assert preview.join_mode is GroupJoinModeEnum.DIRECT
    assert preview.member_count == 1


async def test_preview_exposes_searchable_but_closed_group() -> None:
    user = _current_user()
    group = make_group(
        name='ListedOnly', searchable=True, join_mode=GroupJoinModeEnum.DISABLED)
    env = _build([group])

    preview = await env.service.get_group_preview(group.id, user)
    assert preview.name == 'ListedOnly'
    assert preview.join_mode is GroupJoinModeEnum.DISABLED


async def test_join_direct_creates_member_and_is_idempotent() -> None:
    user = _current_user()
    group = make_group(join_mode=GroupJoinModeEnum.DIRECT)
    env = _build([group])

    result = await env.service.join_group(group.id, JoinGroupIn(), user)
    assert result.status is JoinGroupOutcomeEnum.JOINED
    member = await env.member_repo.get_by_group_and_user(group.id, user.user_id)
    assert member is not None
    assert member.role is GroupRoleEnum.MEMBER
    assert any(isinstance(event, GroupMemberChanged)
               for event in env.event_bus.events)
    assert env.audit.writes[-1]['resource'] == 'group_member'
    assert env.audit.writes[-1]['action'] == 'join'

    again = await env.service.join_group(group.id, JoinGroupIn(), user)
    assert again.status is JoinGroupOutcomeEnum.ALREADY_MEMBER


async def test_join_approval_creates_single_pending_request() -> None:
    user = _current_user()
    group = make_group(join_mode=GroupJoinModeEnum.APPROVAL)
    env = _build([group])

    first = await env.service.join_group(
        group.id, JoinGroupIn(message=' 请通过 '), user)
    assert first.status is JoinGroupOutcomeEnum.PENDING
    assert first.request is not None
    assert first.request.status is GroupJoinRequestStatusEnum.PENDING
    assert first.request.message == '请通过'

    second = await env.service.join_group(
        group.id, JoinGroupIn(message='再申请'), user)
    assert second.status is JoinGroupOutcomeEnum.PENDING
    assert second.request is not None
    assert second.request.id == first.request.id
    assert len(env.join_repo.requests) == 1
    # 申请 / 重复申请不写审计
    assert env.audit.writes == []


async def test_join_rejects_disabled_and_archived_groups() -> None:
    user = _current_user()
    disabled = make_group(name='Disabled')
    archived = make_group(
        name='Archived', status=GroupStatusEnum.ARCHIVED,
        join_mode=GroupJoinModeEnum.DIRECT)
    env = _build([disabled, archived])

    with pytest.raises(GroupJoinDisabledException):
        await env.service.join_group(disabled.id, JoinGroupIn(), user)
    with pytest.raises(InvalidGroupStateException):
        await env.service.join_group(archived.id, JoinGroupIn(), user)


async def test_approve_creates_member_and_accepts_request() -> None:
    manager = _current_user(username='manager')
    applicant_id = UserId(uuid4())
    group = make_group(join_mode=GroupJoinModeEnum.APPROVAL)
    pending = _pending(group.id, applicant_id)
    env = _build(
        [group],
        capabilities={GroupCapabilityEnum.GROUP_MANAGE_MEMBERS},
        users=[UserRefOut(id=applicant_id, username='alice', nickname='Alice')],
        join_requests=[pending],
    )

    out = await env.service.approve_join_request(group.id, pending.id, manager)

    assert out.status is GroupJoinRequestStatusEnum.ACCEPTED
    member = await env.member_repo.get_by_group_and_user(group.id, applicant_id)
    assert member is not None
    assert member.role is GroupRoleEnum.MEMBER
    assert any(isinstance(event, GroupMemberChanged)
               for event in env.event_bus.events)
    assert env.audit.writes[-1]['resource'] == 'group_join_request'
    assert env.audit.writes[-1]['action'] == 'approve'
    assert env.audit.writes[-1]['target_name'] == 'Alice'


async def test_approve_invalidates_when_already_member() -> None:
    manager = _current_user(username='manager')
    applicant_id = UserId(uuid4())
    group = make_group(join_mode=GroupJoinModeEnum.APPROVAL)
    pending = _pending(group.id, applicant_id)
    env = _build(
        [group],
        capabilities={GroupCapabilityEnum.GROUP_MANAGE_MEMBERS},
        members=[_member(group.id, applicant_id)],
        join_requests=[pending],
    )

    with pytest.raises(GroupJoinRequestInvalidatedException):
        await env.service.approve_join_request(group.id, pending.id, manager)

    stored = await env.join_repo.get(pending.id)
    assert stored is not None
    assert stored.status is GroupJoinRequestStatusEnum.INVALIDATED
    assert stored.invalid_reason is not None
    assert env.audit.writes[-1]['action'] == 'invalidate'


async def test_approve_requires_manage_members() -> None:
    manager = _current_user(username='manager')
    applicant_id = UserId(uuid4())
    group = make_group(join_mode=GroupJoinModeEnum.APPROVAL)
    pending = _pending(group.id, applicant_id)
    env = _build([group], join_requests=[pending])

    with pytest.raises(CollaborationPermissionDeniedException):
        await env.service.approve_join_request(group.id, pending.id, manager)


async def test_reject_and_cancel() -> None:
    applicant = _current_user(username='alice')
    other = _current_user(username='bob')
    manager = _current_user(username='manager')
    group = make_group(join_mode=GroupJoinModeEnum.APPROVAL)
    pending = _pending(group.id, applicant.user_id)
    env = _build(
        [group],
        capabilities={GroupCapabilityEnum.GROUP_MANAGE_MEMBERS},
        users=[UserRefOut(id=applicant.user_id, username='alice', nickname='Alice')],
        join_requests=[pending],
    )

    with pytest.raises(CollaborationPermissionDeniedException):
        await env.service.cancel_join_request(group.id, pending.id, other)
    cancelled = await env.service.cancel_join_request(
        group.id, pending.id, applicant)
    assert cancelled.status is GroupJoinRequestStatusEnum.CANCELLED
    # 申请 / 取消不写审计
    assert env.audit.writes == []

    second = _pending(group.id, applicant.user_id)
    await env.join_repo.create(second)
    rejected = await env.service.reject_join_request(
        group.id, second.id, manager)
    assert rejected.status is GroupJoinRequestStatusEnum.REJECTED
    assert env.audit.writes[-1]['action'] == 'reject'


async def test_list_group_join_requests_and_mine() -> None:
    applicant = _current_user(username='alice')
    manager = _current_user(username='manager')
    group = make_group(name='G', join_mode=GroupJoinModeEnum.APPROVAL)
    pending = _pending(group.id, applicant.user_id)
    env = _build(
        [group],
        capabilities={GroupCapabilityEnum.GROUP_MANAGE_MEMBERS},
        users=[UserRefOut(id=applicant.user_id, username='alice', nickname='Alice')],
        join_requests=[pending],
    )

    listed = await env.service.list_group_join_requests(
        group.id, GetJoinRequestsIn(status=GroupJoinRequestStatusEnum.PENDING),
        manager)
    assert [item.id for item in listed] == [pending.id]
    assert listed[0].applicant is not None
    assert listed[0].applicant.username == 'alice'

    mine = await env.service.list_my_join_requests(GetJoinRequestsIn(), applicant)
    assert [item.id for item in mine] == [pending.id]
    assert mine[0].group is not None
    assert mine[0].group.name == 'G'


async def test_update_access_policy_invalidates_pending_when_disabling() -> None:
    owner = _current_user(username='owner')
    applicant_id = UserId(uuid4())
    group = make_group(
        searchable=True, join_mode=GroupJoinModeEnum.APPROVAL)
    pending = _pending(group.id, applicant_id)
    env = _build(
        [group],
        capabilities={GroupCapabilityEnum.GROUP_MANAGE_ACCESS},
        join_requests=[pending],
    )
    service = GroupApplicationService(
        in_transaction=fake_transaction,
        group_repo=env.group_repo,
        member_repo=env.member_repo,
        join_request_repo=env.join_repo,
        relation_repo=None,
        request_repo=None,
        transfer_repo=None,
        resource_repo=None,
        share_repo=None,
        ownership_service=None,
        access=env.access,
        owner_refs=env.owner_refs,
        audit_log_writer=env.audit,
        event_bus=env.event_bus,
    )

    out = await service.update_access_policy(
        UpdateGroupAccessPolicyIn(
            id=group.id, searchable=True, join_mode=GroupJoinModeEnum.DISABLED),
        owner)

    assert out.searchable is True
    assert out.join_mode is GroupJoinModeEnum.DISABLED
    stored = await env.join_repo.get(pending.id)
    assert stored is not None
    assert stored.status is GroupJoinRequestStatusEnum.INVALIDATED
    audit = env.audit.writes[-1]
    assert audit['resource'] == 'group'
    assert audit['action'] == 'update_access'
    assert audit['detail']['invalidated_join_requests'] == 1


async def test_update_access_policy_requires_manage_access_capability() -> None:
    owner = _current_user(username='owner')
    group = make_group()
    env = _build([group])
    service = GroupApplicationService(
        in_transaction=fake_transaction,
        group_repo=env.group_repo,
        member_repo=env.member_repo,
        join_request_repo=env.join_repo,
        relation_repo=None,
        request_repo=None,
        transfer_repo=None,
        resource_repo=None,
        share_repo=None,
        ownership_service=None,
        access=env.access,
        owner_refs=env.owner_refs,
        audit_log_writer=env.audit,
        event_bus=env.event_bus,
    )

    with pytest.raises(CollaborationPermissionDeniedException):
        await service.update_access_policy(
            UpdateGroupAccessPolicyIn(
                id=group.id, searchable=True, join_mode=GroupJoinModeEnum.DIRECT),
            owner)
