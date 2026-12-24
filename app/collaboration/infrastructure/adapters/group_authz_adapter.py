"""GroupAuthzPort 的 SpiceDB 实现。

事实源在 DB，这里只做关系投影与判定；schema 由 collaboration 持有，
bootstrap 调 `ensure_schema` 幂等写入。引擎不可用时 fail-closed。
"""
from pathlib import Path
from uuid import UUID

import grpc
from authzed.api.v1 import (
    CheckPermissionRequest,
    CheckPermissionResponse,
    Consistency,
    DeleteRelationshipsRequest,
    LookupResourcesRequest,
    LookupSubjectsRequest,
    ObjectReference,
    ReadRelationshipsRequest,
    Relationship,
    RelationshipFilter,
    RelationshipUpdate,
    SubjectFilter,
    SubjectReference,
    WriteRelationshipsRequest,
    WriteSchemaRequest,
    ZedToken,
)

from app.collaboration.application.common.ports import GroupAuthzException, GroupAuthzPort
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group_resource.enums import ResourcePermissionEnum
from app.collaboration.domain.shared.enums import (
    GroupOwnerKindEnum,
    GroupRelationRoleEnum,
    GroupRoleEnum,
    GroupVisibilityEnum,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import UserId
from app.core.infrastructure.authz import get_authz_client

_SCHEMA_PATH = Path(__file__).with_name('group_authz.zed')

_ROLE_PERMISSIONS: dict[GroupRoleEnum, str] = {
    GroupRoleEnum.OWNER: 'is_owner',
    GroupRoleEnum.MANAGER: 'is_manager',
    GroupRoleEnum.MEMBER: 'is_member',
    GroupRoleEnum.GUEST: 'is_guest',
}

_DIRECT_MEMBER_RELATIONS = ('manager', 'member', 'guest')
_SOURCE_RELATIONS = ('manager_source', 'member_source', 'guest_source')

# 进程级最新 zookie（按连接名）：写后用它做 at_least_as_fresh 读。
# 单进程部署下保证 read-your-writes；多副本/多进程需换成共享存储（Redis）。
_latest_tokens: dict[str, str] = {}


def _user_subject(user_id: UserId) -> SubjectReference:
    return SubjectReference(object=ObjectReference(
        object_type='user', object_id=str(user_id.value)))


def _group_subject(group_id: GroupId) -> SubjectReference:
    return SubjectReference(object=ObjectReference(
        object_type='group', object_id=str(group_id.value)))


def _group_object(group_id: GroupId) -> ObjectReference:
    return ObjectReference(object_type='group', object_id=str(group_id.value))


def _resource_object_id(module_code: str, resource_type: str,
                        resource_id: UUID) -> str:
    # SpiceDB object id 只允许 [a-zA-Z0-9/_|\-=+]；用 '/' 分隔跨模块资源引用
    return f'{module_code}/{resource_type}/{resource_id}'


def _relationship(resource: ObjectReference, relation: str,
                  subject: SubjectReference) -> Relationship:
    return Relationship(resource=resource, relation=relation, subject=subject)


def _relationship_key(relationship: Relationship) -> tuple:
    subject = relationship.subject
    return (
        relationship.resource.object_type,
        relationship.resource.object_id,
        relationship.relation,
        subject.object.object_type,
        subject.object.object_id,
        subject.optional_relation,
    )


class _UpdateBuilder:
    """同一请求内去重：TOUCH 优先于 DELETE（相同关系不重复提交）。"""

    def __init__(self) -> None:
        self._updates: dict[tuple, RelationshipUpdate] = {}

    def touch(self, resource: ObjectReference, relation: str,
              subject: SubjectReference) -> None:
        relationship = _relationship(resource, relation, subject)
        self._updates[_relationship_key(relationship)] = RelationshipUpdate(
            operation=RelationshipUpdate.OPERATION_TOUCH,
            relationship=relationship,
        )

    def delete(self, resource: ObjectReference, relation: str,
               subject: SubjectReference) -> None:
        relationship = _relationship(resource, relation, subject)
        key = _relationship_key(relationship)
        existing = self._updates.get(key)
        if existing is not None and existing.operation == RelationshipUpdate.OPERATION_TOUCH:
            return
        self._updates[key] = RelationshipUpdate(
            operation=RelationshipUpdate.OPERATION_DELETE,
            relationship=relationship,
        )

    def build(self) -> list[RelationshipUpdate]:
        return list(self._updates.values())


def _owner_edge(group_id: GroupId, owner_kind: GroupOwnerKindEnum,
                owner_id: UUID) -> tuple[str, SubjectReference]:
    if owner_kind is GroupOwnerKindEnum.GROUP:
        return 'owner_group', _group_subject(GroupId(owner_id))
    return 'owner', _user_subject(UserId(owner_id))


class GroupAuthzAdapter(GroupAuthzPort):
    """SpiceDB 关系投影 / 判定实现。"""

    def __init__(self, *, connection: str, timeout_seconds: float = 5.0) -> None:
        self._connection = connection
        self._timeout = timeout_seconds

    @property
    def _client(self):
        return get_authz_client(self._connection)

    def _consistency(self) -> Consistency:
        token = _latest_tokens.get(self._connection)
        if token:
            return Consistency(at_least_as_fresh=ZedToken(token=token))
        return Consistency(minimize_latency=True)

    def _remember(self, token: str | None) -> None:
        if token:
            _latest_tokens[self._connection] = token

    async def _write(self, updates: list[RelationshipUpdate]) -> None:
        if not updates:
            return
        response = await self._rpc(self._client.WriteRelationships(
            WriteRelationshipsRequest(updates=updates),
            timeout=self._timeout,
        ))
        self._remember(response.written_at.token)

    async def _rpc(self, awaitable):
        try:
            return await awaitable
        except grpc.aio.AioRpcError as exc:
            raise GroupAuthzException(
                f'授权引擎调用失败：{exc.details() or exc.code().name}') from exc

    # ---------------- schema / 读 ----------------

    async def ensure_schema(self) -> None:
        schema = _SCHEMA_PATH.read_text(encoding='utf-8')
        response = await self._rpc(self._client.WriteSchema(
            WriteSchemaRequest(schema=schema), timeout=self._timeout))
        self._remember(response.written_at.token)

    async def can(self, user_id: UserId, group_id: GroupId,
                  capability: GroupCapabilityEnum) -> bool:
        response = await self._rpc(self._client.CheckPermission(
            CheckPermissionRequest(
                consistency=self._consistency(),
                resource=_group_object(group_id),
                permission=capability.value,
                subject=_user_subject(user_id),
            ),
            timeout=self._timeout,
        ))
        return (response.permissionship
                == CheckPermissionResponse.PERMISSIONSHIP_HAS_PERMISSION)

    async def resolve_role(self, user_id: UserId,
                           group_id: GroupId) -> GroupRoleEnum | None:
        for role in (GroupRoleEnum.OWNER, GroupRoleEnum.MANAGER,
                     GroupRoleEnum.MEMBER, GroupRoleEnum.GUEST):
            if await self._check(user_id, _group_object(group_id),
                                 _ROLE_PERMISSIONS[role]):
                return role
        return None

    async def _check(self, user_id: UserId, resource: ObjectReference,
                     permission: str) -> bool:
        response = await self._rpc(self._client.CheckPermission(
            CheckPermissionRequest(
                consistency=self._consistency(),
                resource=resource,
                permission=permission,
                subject=_user_subject(user_id),
            ),
            timeout=self._timeout,
        ))
        return (response.permissionship
                == CheckPermissionResponse.PERMISSIONSHIP_HAS_PERMISSION)

    async def list_group_ids(self, user_id: UserId,
                             capability: GroupCapabilityEnum) -> set[GroupId]:
        return await self._lookup_group_ids(capability.value, user_id)

    async def list_group_ids_by_role(self, user_id: UserId,
                                     role: GroupRoleEnum) -> set[GroupId]:
        return await self._lookup_group_ids(_ROLE_PERMISSIONS[role], user_id)

    async def list_direct_group_ids(self, user_id: UserId) -> set[GroupId]:
        return await self._lookup_group_ids('direct_view', user_id)

    async def participants(self, group_id: GroupId) -> set[UserId]:
        user_ids: set[UserId] = set()
        try:
            async for response in self._client.LookupSubjects(
                    LookupSubjectsRequest(
                        consistency=self._consistency(),
                        resource=_group_object(group_id),
                        permission='participant',
                        subject_object_type='user',
                    ),
                    timeout=self._timeout,
            ):
                user_ids.add(UserId(UUID(response.subject_object_id)))
        except grpc.aio.AioRpcError as exc:
            raise GroupAuthzException(
                f'授权引擎调用失败：{exc.details() or exc.code().name}') from exc
        return user_ids

    async def can_resource(self, user_id: UserId, *, module_code: str,
                           resource_type: str, resource_id: UUID,
                           permission: ResourcePermissionEnum) -> bool:
        return await self._check(
            user_id,
            ObjectReference(
                object_type='resource',
                object_id=_resource_object_id(module_code, resource_type, resource_id),
            ),
            permission.value,
        )

    async def list_allowed_resources(
            self, user_id: UserId, *, module_code: str, resource_type: str,
            permission: ResourcePermissionEnum) -> set[UUID]:
        prefix = f'{module_code}/{resource_type}/'
        resource_ids: set[UUID] = set()
        try:
            async for response in self._client.LookupResources(
                    LookupResourcesRequest(
                        consistency=self._consistency(),
                        resource_object_type='resource',
                        permission=permission.value,
                        subject=_user_subject(user_id),
                    ),
                    timeout=self._timeout,
            ):
                object_id = response.resource_object_id
                if not object_id.startswith(prefix):
                    continue
                try:
                    resource_ids.add(UUID(object_id.removeprefix(prefix)))
                except ValueError:
                    continue
        except grpc.aio.AioRpcError as exc:
            raise GroupAuthzException(
                f'授权引擎调用失败：{exc.details() or exc.code().name}') from exc
        return resource_ids

    async def _lookup_group_ids(self, permission: str,
                                user_id: UserId) -> set[GroupId]:
        group_ids: set[GroupId] = set()
        try:
            async for response in self._client.LookupResources(
                    LookupResourcesRequest(
                        consistency=self._consistency(),
                        resource_object_type='group',
                        permission=permission,
                        subject=_user_subject(user_id),
                    ),
                    timeout=self._timeout,
            ):
                try:
                    group_ids.add(GroupId(UUID(response.resource_object_id)))
                except ValueError:
                    continue
        except grpc.aio.AioRpcError as exc:
            raise GroupAuthzException(
                f'授权引擎调用失败：{exc.details() or exc.code().name}') from exc
        return group_ids

    # ---------------- 写 ----------------

    async def set_group_owner(
            self, group_id: GroupId, owner_kind: GroupOwnerKindEnum,
            owner_id: UUID) -> None:
        resource = _group_object(group_id)
        # 读现有 owner / owner_group 边：转让时清理旧主体；重放也收敛到当前 owner
        existing = [
            *await self._read_relationships(resource, 'owner'),
            *await self._read_relationships(resource, 'owner_group'),
        ]
        builder = _UpdateBuilder()
        for relationship in existing:
            builder.delete(relationship.resource, relationship.relation,
                           relationship.subject)
        relation, subject = _owner_edge(group_id, owner_kind, owner_id)
        builder.touch(resource, relation, subject)
        await self._write(builder.build())

    async def set_group_member(self, group_id: GroupId, user_id: UserId,
                               role: GroupRoleEnum | None) -> None:
        if role is GroupRoleEnum.OWNER:
            raise ValueError('owner 不能作为直接成员角色写入引擎')
        resource = _group_object(group_id)
        subject = _user_subject(user_id)
        builder = _UpdateBuilder()
        for relation in _DIRECT_MEMBER_RELATIONS:
            builder.delete(resource, relation, subject)
        if role is not None:
            builder.touch(resource, role.value, subject)
        await self._write(builder.build())

    async def set_group_relation(
            self, source_group_id: GroupId, target_group_id: GroupId,
            role: GroupRelationRoleEnum | None) -> None:
        target = _group_object(target_group_id)
        source = _group_subject(source_group_id)
        builder = _UpdateBuilder()
        for relation in _SOURCE_RELATIONS:
            builder.delete(target, relation, source)
        if role is not None:
            builder.touch(target, f'{role.value}_source', source)
        await self._write(builder.build())

    async def sync_group_resource(
            self, *, group_id: GroupId, previous_group_id: GroupId | None,
            module_code: str, resource_type: str, resource_id: UUID,
            created_by: UserId, previous_created_by: UserId | None,
            visibility: GroupVisibilityEnum) -> None:
        resource = ObjectReference(
            object_type='resource',
            object_id=_resource_object_id(module_code, resource_type, resource_id),
        )
        builder = _UpdateBuilder()

        builder.touch(resource, 'creator', _user_subject(created_by))
        if previous_created_by is not None and previous_created_by != created_by:
            builder.delete(resource, 'creator', _user_subject(previous_created_by))

        builder.touch(resource, 'owner_group', _group_subject(group_id))
        if previous_group_id is not None and previous_group_id != group_id:
            builder.delete(resource, 'owner_group', _group_subject(previous_group_id))

        # visible_to_* 只服务 visibility，与显式共享的 viewer_* 分离；
        # 该资源上的可见性边全部删除后按当前 visibility 重写（不需要知道旧组）。
        existing_visibility = [
            *await self._read_relationships(resource, 'visible_to_group'),
            *await self._read_relationships(resource, 'visible_to_participants'),
        ]
        for relationship in existing_visibility:
            builder.delete(relationship.resource, relationship.relation,
                           relationship.subject)
        match visibility:
            case GroupVisibilityEnum.GROUP:
                builder.touch(resource, 'visible_to_group', _group_subject(group_id))
            case GroupVisibilityEnum.PARTICIPANTS:
                builder.touch(resource, 'visible_to_participants',
                              _group_subject(group_id))
            case GroupVisibilityEnum.SELF:
                pass

        await self._write(builder.build())

    async def sync_resource_shares(
            self, *, module_code: str, resource_type: str, resource_id: UUID,
            user_ids: set[UserId], group_ids: set[GroupId]) -> None:
        resource = ObjectReference(
            object_type='resource',
            object_id=_resource_object_id(module_code, resource_type, resource_id),
        )
        builder = _UpdateBuilder()

        desired_users = {str(user_id.value) for user_id in user_ids}
        desired_groups = {str(group_id.value) for group_id in group_ids}

        for relationship in await self._read_relationships(resource, 'viewer_user'):
            if relationship.subject.object.object_id not in desired_users:
                builder.delete(resource, 'viewer_user', relationship.subject)
        for user_id in user_ids:
            builder.touch(resource, 'viewer_user', _user_subject(user_id))

        for relationship in await self._read_relationships(resource, 'viewer_group'):
            if relationship.subject.object.object_id not in desired_groups:
                builder.delete(resource, 'viewer_group', relationship.subject)
        for group_id in group_ids:
            builder.touch(resource, 'viewer_group', _group_subject(group_id))

        await self._write(builder.build())

    async def remove_group_resource(self, *, module_code: str,
                                    resource_type: str,
                                    resource_id: UUID) -> None:
        await self._delete(RelationshipFilter(
            resource_type='resource',
            optional_resource_id=_resource_object_id(
                module_code, resource_type, resource_id),
        ))

    async def delete_user(self, user_id: UserId) -> None:
        subject_filter = SubjectFilter(
            subject_type='user', optional_subject_id=str(user_id.value))
        for resource_type in ('group', 'resource'):
            await self._delete(RelationshipFilter(
                resource_type=resource_type,
                optional_subject_filter=subject_filter,
            ))

    async def delete_group(self, group_id: GroupId, *,
                           purge_resources: bool = False) -> None:
        group_id_str = str(group_id.value)
        # 该组作为 resource 的全部出边（owner/member/source、owner_group、资源归属）
        await self._delete(RelationshipFilter(
            resource_type='group',
            optional_resource_id=group_id_str,
        ))
        # 该组作为 subject 的全部入边（别的组指向它的 owner_group / *_source）
        await self._delete(RelationshipFilter(
            resource_type='group',
            optional_subject_filter=SubjectFilter(
                subject_type='group',
                optional_subject_id=group_id_str,
            ),
        ))
        if purge_resources:
            # 硬删专用：resource 对象上以该组为 subject 的边
            # （owner_group / visible_to_group / visible_to_participants / viewer_group）。
            # 解散不删，保留给恢复后资源关系复活。
            await self._delete(RelationshipFilter(
                resource_type='resource',
                optional_subject_filter=SubjectFilter(
                    subject_type='group',
                    optional_subject_id=group_id_str,
                ),
            ))

    async def _read_relationships(self, resource: ObjectReference,
                                  relation: str) -> list[Relationship]:
        relationships: list[Relationship] = []
        try:
            async for response in self._client.ReadRelationships(
                    ReadRelationshipsRequest(
                        consistency=self._consistency(),
                        relationship_filter=RelationshipFilter(
                            resource_type=resource.object_type,
                            optional_resource_id=resource.object_id,
                            optional_relation=relation,
                        ),
                    ),
                    timeout=self._timeout,
            ):
                relationships.append(response.relationship)
        except grpc.aio.AioRpcError as exc:
            raise GroupAuthzException(
                f'授权引擎调用失败：{exc.details() or exc.code().name}') from exc
        return relationships

    async def _delete(self, relationship_filter: RelationshipFilter) -> None:
        response = await self._rpc(self._client.DeleteRelationships(
            DeleteRelationshipsRequest(relationship_filter=relationship_filter),
            timeout=self._timeout,
        ))
        self._remember(response.deleted_at.token)
