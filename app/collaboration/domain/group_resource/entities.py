from datetime import UTC, datetime
from uuid import UUID

from pydantic import field_validator

from app.core.domain.entities import AuditableEntity
from app.collaboration.domain.group_resource.exceptions import (
    InvalidGroupResourceException,
)
from app.collaboration.domain.shared.value_objects import GroupId, GroupResourceId

MODULE_CODE_MAX_LENGTH = 64
RESOURCE_TYPE_MAX_LENGTH = 64
RESOURCE_NAME_MAX_LENGTH = 255


def _now() -> datetime:
    return datetime.now(UTC)


def _clean_code(value: str, label: str) -> str:
    value = value.strip()
    if not value or len(value) > MODULE_CODE_MAX_LENGTH:
        raise InvalidGroupResourceException(
            f'{label} 长度必须在 1-{MODULE_CODE_MAX_LENGTH} 之间')
    # 引擎 object id 用 '/' 连接 module_code / resource_type / resource_id，
    # code 自身不能再含 '/'，否则引用会分叉
    if '/' in value:
        raise InvalidGroupResourceException(f'{label} 不能包含 "/"')
    return value


def _clean_name(value: str) -> str:
    value = value.strip()
    if not value or len(value) > RESOURCE_NAME_MAX_LENGTH:
        raise InvalidGroupResourceException(
            f'资源名称长度必须在 1-{RESOURCE_NAME_MAX_LENGTH} 之间')
    return value


class GroupResource(AuditableEntity[UUID]):
    """组资源索引（模块写入的**薄投影**：类型化引用 + 展示快照）。

    - 权威记录仍在业务模块；这里只保留列表展示与平台判断所需的最小字段；
    - `(module_code, resource_type, resource_id)` 唯一，即资源的跨模块身份；
    - `deleted_at` 跟随资源软删 / 恢复；平台永远不主动删模块数据。
    """

    id: GroupResourceId
    group_id: GroupId
    module_code: str
    resource_type: str
    resource_id: UUID
    name: str
    resource_created_at: datetime

    @field_validator('module_code')
    @classmethod
    def _validate_module_code(cls, value: str) -> str:
        return _clean_code(value, 'module_code')

    @field_validator('resource_type')
    @classmethod
    def _validate_resource_type(cls, value: str) -> str:
        return _clean_code(value, 'resource_type')

    @field_validator('name')
    @classmethod
    def _validate_name(cls, value: str) -> str:
        return _clean_name(value)

    @classmethod
    def create(cls, *, group_id: GroupId, module_code: str,
               resource_type: str, resource_id: UUID, name: str,
               resource_created_at: datetime,
               created_by: UUID) -> 'GroupResource':
        return cls(
            id=GroupResourceId.new(),
            group_id=group_id,
            module_code=module_code,
            resource_type=resource_type,
            resource_id=resource_id,
            name=name,
            resource_created_at=resource_created_at,
            created_at=_now(),
            created_by=created_by,
        )

    def sync(self, *, group_id: GroupId, name: str, operator_id: UUID) -> None:
        """同步展示快照：改名 / 转移组后调用；若之前被标记删除则复活。"""
        self.group_id = group_id
        self.name = _clean_name(name)
        self.deleted_at = None
        self.deleted_by = None
        self._stamp(operator_id)

    def remove(self, operator_id: UUID | None) -> None:
        """跟随资源软删；幂等。"""
        if self.is_deleted:
            return
        self.deleted_at = _now()
        self.deleted_by = operator_id
        self._stamp(operator_id)

    def _stamp(self, operator_id: UUID | None) -> None:
        self.updated_by = operator_id
        self.updated_at = _now()
