"""Group 聚合的 tortoise 仓储实现。"""

from tortoise.expressions import Q

from app.collaboration.domain.group.entities import Group
from app.collaboration.domain.group.enums import GroupSortFieldEnum
from app.collaboration.domain.group.repositories import GroupRepository, SearchGroup
from app.collaboration.domain.shared.enums import GroupOwnerKindEnum, SortOrderEnum
from app.collaboration.domain.shared.value_objects import GroupId
from app.collaboration.infrastructure.persistence.tortoise.postgres.models import GroupModel
from app.contracts.iam import UserId
from app.core.utils.schemas import PageResult

_SORT_COLUMNS = {
    GroupSortFieldEnum.NAME: 'name',
    GroupSortFieldEnum.CREATED_AT: 'created_at',
    GroupSortFieldEnum.UPDATED_AT: 'updated_at',
}


def to_domain(m: GroupModel) -> Group:
    return Group(
        id=GroupId(m.id),
        name=m.name,
        description=m.description,
        owner_kind=m.owner_kind,
        owner_id=m.owner_id,
        status=m.status,
        searchable=m.searchable,
        join_mode=m.join_mode,
        created_at=m.created_at,
        created_by=m.created_by,
        updated_at=m.updated_at,
        updated_by=m.updated_by,
        deleted_at=m.deleted_at,
        deleted_by=m.deleted_by,
    )


def to_model_fields(g: Group) -> dict:
    return {
        'id': g.id.value,
        'name': g.name,
        'description': g.description,
        'owner_kind': g.owner_kind,
        'owner_id': g.owner_id,
        'status': g.status,
        'searchable': g.searchable,
        'join_mode': g.join_mode,
        'created_at': g.created_at,
        'created_by': g.created_by.value,
        'updated_at': g.updated_at,
        'updated_by': g.updated_by.value if g.updated_by is not None else None,
        'deleted_at': g.deleted_at,
        'deleted_by': g.deleted_by.value if g.deleted_by is not None else None,
    }


class GroupRepositoryTortoiseImpl(GroupRepository):

    async def get(self, entity_id: GroupId, *, include_deleted: bool = False) -> Group | None:
        qs = GroupModel.filter(id=entity_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        model = await qs.first()
        return to_domain(model) if model else None

    async def create(self, entity: Group) -> Group:
        await GroupModel.create(**to_model_fields(entity))
        return entity

    async def bulk_create(self, entities: list[Group]) -> None:
        if not entities:
            return
        await GroupModel.bulk_create([GroupModel(**to_model_fields(e)) for e in entities])

    async def update(self, entity: Group) -> Group:
        fields = to_model_fields(entity)
        fields.pop('id')
        await GroupModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(self, entity_ids: GroupId | list[GroupId]) -> int:
        ids = ([i.value for i in entity_ids] if isinstance(entity_ids, list)
               else [entity_ids.value])
        return await GroupModel.filter(id__in=ids).delete()

    async def get_by_ids(self, group_ids: list[GroupId], *,
                         include_deleted: bool = False) -> list[Group]:
        if not group_ids:
            return []
        qs = GroupModel.filter(id__in=[g.value for g in group_ids])
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def search(self, search_by: SearchGroup, page_size: int,
                     page: int) -> PageResult[Group]:
        qs = (GroupModel.filter(deleted_at__isnull=False) if search_by.deleted
              else GroupModel.filter(deleted_at__isnull=True))
        if search_by.group_ids is not None:
            if not search_by.group_ids:
                return PageResult(page=page, page_size=page_size, total=0, data=[])
            qs = qs.filter(id__in=[g.value for g in search_by.group_ids])
        if search_by.status is not None:
            qs = qs.filter(status=search_by.status)
        if search_by.searchable is not None:
            qs = qs.filter(searchable=search_by.searchable)
        if search_by.owner_kind is not None:
            qs = qs.filter(owner_kind=search_by.owner_kind)
        if search_by.owner_id is not None:
            qs = qs.filter(owner_id=search_by.owner_id)
        if search_by.keyword:
            qs = qs.filter(
                Q(name__icontains=search_by.keyword)
                | Q(description__icontains=search_by.keyword))

        total = await qs.count()
        prefix = '-' if search_by.order is SortOrderEnum.DESC else ''
        column = _SORT_COLUMNS[search_by.sort_by]
        models = await qs.order_by(
            f'{prefix}{column}', f'{prefix}id',
        ).offset((page - 1) * page_size).limit(page_size)
        return PageResult(
            page=page,
            page_size=page_size,
            total=total,
            data=[to_domain(m) for m in models],
        )

    async def get_owned_by_groups(self, group_ids: list[GroupId], *,
                                  include_deleted: bool = False) -> list[Group]:
        if not group_ids:
            return []
        qs = GroupModel.filter(
            owner_kind=GroupOwnerKindEnum.GROUP,
            owner_id__in=[g.value for g in group_ids],
        )
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_owned_by_user(self, user_id: UserId, *,
                                include_deleted: bool = False) -> list[Group]:
        qs = GroupModel.filter(
            owner_kind=GroupOwnerKindEnum.USER,
            owner_id=user_id.value,
        )
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]
