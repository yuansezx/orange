"""User 聚合的 tortoise 仓储实现（含 领域 User ↔ UserModel 的映射）。

映射归仓储负责（DDD：仓储处理实体与表模型的转换）。
"""
from tortoise.expressions import Q

from app.core.utils.schemas import PageResult
from app.iam.domain.current_user.entities import CurrentUser
from app.iam.domain.shared.enums import DataScopeEnum, SortOrderEnum, StatusEnum
from app.iam.domain.shared.value_objects import DataScopeSpec, DeptId, Email, Phone, UserId
from app.iam.domain.user.entities import User
from app.iam.domain.user.enums import UserSortFieldEnum, UserTypeEnum
from app.iam.domain.user.repositories import SearchUser, UserRepository
from app.iam.infrastructure.persistence.tortoise.postgres.models import UserModel
from app.iam.infrastructure.persistence.tortoise.postgres.repositories._scope import scope_filter

_USER_SORT_COLUMNS = {
    UserSortFieldEnum.USERNAME: 'username',
    UserSortFieldEnum.NICKNAME: 'nickname',
    UserSortFieldEnum.CREATED_AT: 'created_at',
    UserSortFieldEnum.UPDATED_AT: 'updated_at',
}


def to_domain(m: UserModel) -> User:
    return User(
        id=UserId(m.id),
        username=m.username,
        nickname=m.nickname,
        password_hash=m.password_hash,
        email=Email(m.email) if m.email else None,
        phone=Phone(m.phone) if m.phone else None,
        user_type=m.user_type,
        status=m.status,
        need_change_password=m.need_change_password,
        password_updated_at=m.password_updated_at,
        description=m.description,
        avatar_key=m.avatar_key,
        dept_id=DeptId(m.dept_id) if m.dept_id else None,
        created_at=m.created_at,
        created_by=UserId(m.created_by),
        updated_at=m.updated_at,
        updated_by=UserId(m.updated_by) if m.updated_by else None,
        deleted_at=m.deleted_at,
        deleted_by=UserId(m.deleted_by) if m.deleted_by else None,
    )


def to_model_fields(u: User) -> dict:
    """领域实体 → 表模型字段字典（必须覆盖所有列）。"""
    return {
        'id': u.id.value,
        'username': u.username,
        'nickname': u.nickname,
        'password_hash': u.password_hash,
        'email': u.email.value if u.email else None,
        'phone': u.phone.value if u.phone else None,
        'user_type': u.user_type,
        'status': u.status,
        'need_change_password': u.need_change_password,
        'password_updated_at': u.password_updated_at,
        'description': u.description,
        'avatar_key': u.avatar_key,
        'dept_id': u.dept_id.value if u.dept_id else None,
        'created_at': u.created_at,
        'created_by': u.created_by.value,
        'updated_at': u.updated_at,
        'updated_by': u.updated_by.value if u.updated_by else None,
        'deleted_at': u.deleted_at,
        'deleted_by': u.deleted_by.value if u.deleted_by else None,
    }


class UserRepositoryTortoiseImpl(UserRepository):

    async def get(self, entity_id: UserId, *, include_deleted: bool = False) -> User | None:
        qs = UserModel.filter(id=entity_id.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        m = await qs.first()
        return to_domain(m) if m else None

    async def create(self, entity: User) -> User:
        m = await UserModel.create(**to_model_fields(entity))
        return to_domain(m)

    async def bulk_create(self, entities: list[User]) -> list[User]:
        models = [UserModel(**to_model_fields(e)) for e in entities]
        await UserModel.bulk_create(models)
        return [to_domain(m) for m in models]

    async def update(self, entity: User) -> User:
        fields = to_model_fields(entity)
        fields.pop('id')  # 主键不参与更新
        await UserModel.filter(id=entity.id.value).update(**fields)
        return entity

    async def hard_delete(self, entity_ids: UserId | list[UserId]) -> int:
        ids = [i.value for i in entity_ids] if isinstance(entity_ids, list) else [entity_ids.value]
        # 物理删除（tortoise QuerySet.delete 即为物理删）
        return await UserModel.filter(id__in=ids).delete()

    async def get_by_ids(self, user_ids: list[UserId], *,
                         include_deleted: bool = False) -> list[User]:
        qs = UserModel.filter(id__in=[u.value for u in user_ids])
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        return [to_domain(m) for m in await qs]

    async def get_by_username(self, username: str, *,
                              include_deleted: bool = False) -> User | None:
        qs = UserModel.filter(username=username)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        m = await qs.first()
        return to_domain(m) if m else None

    async def get_id_by_username(self, username: str, *,
                                 include_deleted: bool = False) -> UserId | None:
        qs = UserModel.filter(username=username)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        ids = await qs.values_list('id', flat=True)
        return UserId(ids[0]) if ids else None

    async def get_id_by_phone(self, phone: Phone, *,
                              include_deleted: bool = False) -> UserId | None:
        qs = UserModel.filter(phone=phone.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        ids = await qs.values_list('id', flat=True)
        return UserId(ids[0]) if ids else None

    async def get_id_by_email(self, email: Email, *,
                              include_deleted: bool = False) -> UserId | None:
        qs = UserModel.filter(email=email.value)
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        ids = await qs.values_list('id', flat=True)
        return UserId(ids[0]) if ids else None

    async def exists_by_user_type(self, user_type: UserTypeEnum) -> bool:
        return await UserModel.filter(user_type=user_type).exists()

    async def exists_by_dept(self, dept_id: DeptId) -> bool:
        return await UserModel.filter(
            dept_id=dept_id.value, deleted_at__isnull=True).exists()

    async def get_allowed_user_ids(self, current_user: CurrentUser,
                                   include_deleted: bool = False) -> set[UserId]:
        spec = current_user.data_scope_spec
        if spec.kind is DataScopeEnum.ALL:
            qs = UserModel.all()
            if not include_deleted:
                qs = qs.filter(deleted_at__isnull=True)
            ids = await qs.values_list('id', flat=True)
            return {UserId(i) for i in ids}
        if spec.kind is DataScopeEnum.SELF:
            return {current_user.user_id}
        qs = UserModel.filter(dept_id__in=[d.value for d in spec.dept_ids])
        if not include_deleted:
            qs = qs.filter(deleted_at__isnull=True)
        ids = await qs.values_list('id', flat=True)
        return {UserId(i) for i in ids}

    async def clear_dept(self, dept_ids: list[DeptId]) -> int:
        if not dept_ids:
            return 0
        return await UserModel.filter(dept_id__in=[d.value for d in dept_ids]).update(dept_id=None)

    async def search(self, search_by: SearchUser, page_size: int, page: int,
                     scope: DataScopeSpec) -> PageResult[User]:
        qs = UserModel.all()

        # 数据范围翻译（仓储只翻译，不推导）；ALL → None（不过滤）
        if (cond := scope_filter(scope)) is not None:
            qs = qs.filter(cond)

        # 限定用户 id（如角色成员）；空集合直接返回空页，避免 IN ()
        if search_by.user_ids is not None:
            if not search_by.user_ids:
                return PageResult(page=page, page_size=page_size, total=0, data=[])
            qs = qs.filter(id__in=[u.value for u in search_by.user_ids])

        # keyword：跨文本字段 OR 模糊
        if search_by.keyword:
            conds = [Q(**{f'{f}__icontains': search_by.keyword})
                     for f in ('username', 'nickname', 'email', 'phone', 'description')]
            cond = conds[0]
            for extra in conds[1:]:
                cond |= extra
            qs = qs.filter(cond)

        if search_by.user_type:
            qs = qs.filter(user_type=search_by.user_type)
        if search_by.dept_id:
            qs = qs.filter(dept_id=search_by.dept_id.value)
        if search_by.need_change_password is not None:
            qs = qs.filter(need_change_password=search_by.need_change_password)
        if search_by.created_at_start:
            qs = qs.filter(created_at__gte=search_by.created_at_start)
        if search_by.created_at_end:
            qs = qs.filter(created_at__lte=search_by.created_at_end)
        if search_by.password_updated_at_start:
            qs = qs.filter(password_updated_at__gte=search_by.password_updated_at_start)
        if search_by.password_updated_at_end:
            qs = qs.filter(password_updated_at__lte=search_by.password_updated_at_end)

        # 删除与业务状态正交：deleted=True 只看回收站，缺省只看未删；status 只筛业务状态
        qs = (qs.filter(deleted_at__isnull=False) if search_by.deleted
              else qs.filter(deleted_at__isnull=True))
        if search_by.status:
            qs = qs.filter(status=search_by.status)

        total = await qs.count()
        prefix = '-' if search_by.order is SortOrderEnum.DESC else ''
        column = _USER_SORT_COLUMNS[search_by.sort_by]
        # 追加 id 同向兜底，保证分页在排序值并列时稳定
        rows = await qs.order_by(
            f'{prefix}{column}', f'{prefix}id',
        ).offset((page - 1) * page_size).limit(page_size)
        return PageResult(page=page, page_size=page_size, total=total, data=[to_domain(m) for m in rows])

    async def search_directory(self, keyword: str | None, page_size: int,
                               page: int) -> PageResult[User]:
        """用户侧目录：未删 ACTIVE；keyword 只匹配 username / nickname；不接数据范围。"""
        qs = UserModel.filter(
            deleted_at__isnull=True, status=StatusEnum.ACTIVE)
        if keyword:
            qs = qs.filter(
                Q(username__icontains=keyword) | Q(nickname__icontains=keyword))
        total = await qs.count()
        rows = await qs.order_by('username', 'id').offset(
            (page - 1) * page_size).limit(page_size)
        return PageResult(page=page, page_size=page_size, total=total,
                          data=[to_domain(m) for m in rows])
