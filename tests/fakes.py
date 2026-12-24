"""L3 应用层测试的假实现：只实现用例实际用到的端口契约。"""
from contextlib import asynccontextmanager

from app.iam.domain.dept.entities import Dept
from app.iam.domain.shared.value_objects import DeptId


@asynccontextmanager
async def fake_transaction():
    """替代 DB 事务：直接用空上下文，不触库。"""
    yield


class FakeEventBus:
    def __init__(self) -> None:
        self.events: list[object] = []

    async def publish(self, event: object) -> None:
        self.events.append(event)


class FakeAuditLogWriter:
    def __init__(self) -> None:
        self.writes: list[dict] = []

    async def write(self, **kwargs) -> None:
        self.writes.append(kwargs)


class FakeDeptAccessService:
    def __init__(self, allowed: bool = True) -> None:
        self.allowed = allowed

    async def can_access(self, dept_ids, current_user,
                         include_deleted: bool = False) -> bool:
        return self.allowed


class FakeDeptRepository:
    """内存部门仓储：按用例需要逐步补齐方法（duck typing，不继承 ABC）。"""

    def __init__(self, depts: list[Dept]) -> None:
        self.depts = {dept.id: dept for dept in depts}

    async def get(self, dept_id: DeptId, *,
                  include_deleted: bool = False) -> Dept | None:
        dept = self.depts.get(dept_id)
        if dept is None or (dept.is_deleted and not include_deleted):
            return None
        return dept

    async def get_by_ids(self, dept_ids: list[DeptId], *,
                         include_deleted: bool = False) -> list[Dept]:
        return [
            dept for dept_id in dept_ids
            if (dept := self.depts.get(dept_id)) is not None
            and (include_deleted or not dept.is_deleted)
        ]

    async def get_by_parent_and_name(
            self, parent_id: DeptId | None, name: str, *,
            include_deleted: bool = False) -> Dept | None:
        for dept in self.depts.values():
            if (dept.parent_id == parent_id and dept.name == name
                    and (include_deleted or not dept.is_deleted)):
                return dept
        return None

    async def get_descendants(self, dept_id: DeptId, *,
                              include_deleted: bool = False) -> list[Dept]:
        return [
            dept for dept in self.depts.values()
            if dept_id in dept.ancestors
            and (include_deleted or not dept.is_deleted)
        ]

    async def create(self, dept: Dept) -> Dept:
        self.depts[dept.id] = dept
        return dept

    async def update(self, dept: Dept) -> Dept:
        self.depts[dept.id] = dept
        return dept

    async def hard_delete(self, dept_ids: DeptId | list[DeptId]) -> int:
        ids = dept_ids if isinstance(dept_ids, list) else [dept_ids]
        for dept_id in ids:
            self.depts.pop(dept_id, None)
        return len(ids)


class FakeUserRepository:
    def __init__(self, dept_ids_with_users=()) -> None:
        self.dept_ids_with_users = set(dept_ids_with_users)

    async def exists_by_dept(self, dept_id: DeptId) -> bool:
        return dept_id in self.dept_ids_with_users

    async def clear_dept(self, dept_ids: list[DeptId]) -> int:
        before = len(self.dept_ids_with_users)
        self.dept_ids_with_users -= set(dept_ids)
        return before - len(self.dept_ids_with_users)


class FakeRoleRepository:
    def __init__(self) -> None:
        self.removed_custom_depts: list[DeptId] = []

    async def remove_custom_depts(self, dept_ids: list[DeptId]) -> int:
        self.removed_custom_depts.extend(dept_ids)
        return len(dept_ids)
