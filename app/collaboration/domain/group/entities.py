from datetime import UTC, datetime
from uuid import UUID

from pydantic import field_validator, model_validator

from app.collaboration.domain.group.exceptions import (
    GroupJoinDisabledException,
    GroupOwnerCycleException,
    InvalidGroupNameException,
    InvalidGroupStateException,
)
from app.collaboration.domain.shared.enums import (
    GroupJoinModeEnum,
    GroupOwnerKindEnum,
    GroupStatusEnum,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import UserId
from app.core.domain.entities import AuditableEntity

GROUP_NAME_MAX_LENGTH = 64


def _now() -> datetime:
    return datetime.now(UTC)


class Group(AuditableEntity[UserId]):
    """协作容器（聚合根）。

    - 所有容器同构 group，不设 team / project 类型；
    - 一个 group 只有一个 owner principal（user 或 group）；
    - `status` 只表达 ACTIVE / ARCHIVED；**解散 = 软删**（写 `deleted_at`），与 status 正交；
    - 归档只冻结内容，不冻结管理（成员 / 角色 / 转让 / 共享出仍可操作）。
    """

    id: GroupId
    name: str
    description: str | None = None
    owner_kind: GroupOwnerKindEnum
    # owner 主体 id：user 或 group 二选一（由 owner_kind 判别）。
    # user 属 iam，跨模块只传裸 UUID；group 虽可用 GroupId，但同一列是联合值，
    # 统一放裸 UUID 避免落库/序列化分叉；需要 GroupId 时用 owner_group_id。
    owner_id: UUID
    status: GroupStatusEnum = GroupStatusEnum.ACTIVE
    # 发现与加入策略（与 status / deleted_at 正交）：
    # - searchable：是否出现在「发现协作组」列表；
    # - join_mode：对外加入方式（默认不开放，私有）。
    searchable: bool = False
    join_mode: GroupJoinModeEnum = GroupJoinModeEnum.DISABLED

    @field_validator('name')
    @classmethod
    def _validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value or len(value) > GROUP_NAME_MAX_LENGTH:
            raise InvalidGroupNameException(
                f'组名长度必须在 1-{GROUP_NAME_MAX_LENGTH} 之间')
        return value

    @model_validator(mode='after')
    def _check_owner_not_self(self):
        """group 不能 owner 自己（owner 图必须是 DAG 的最小局部校验）。"""
        if self.owner_kind is GroupOwnerKindEnum.GROUP and self.owner_id == self.id.value:
            raise GroupOwnerCycleException('组不能以自己为群主')
        return self

    @classmethod
    def create(cls, *, name: str, owner_kind: GroupOwnerKindEnum, owner_id: UUID,
               created_by: UserId, description: str | None = None) -> 'Group':
        return cls(
            id=GroupId.new(),
            name=name,
            description=description,
            owner_kind=owner_kind,
            owner_id=owner_id,
            status=GroupStatusEnum.ACTIVE,
            created_by=created_by,
            created_at=_now(),
        )

    @property
    def is_archived(self) -> bool:
        return self.status is GroupStatusEnum.ARCHIVED

    @property
    def owner_group_id(self) -> GroupId | None:
        """owner 是 group 时返回其 id；owner 是 user 时为 None。"""
        if self.owner_kind is not GroupOwnerKindEnum.GROUP:
            return None
        return GroupId(self.owner_id)

    def is_owned_by_user(self, user_id: UserId) -> bool:
        return (self.owner_kind is GroupOwnerKindEnum.USER
                and self.owner_id == user_id.value)

    def is_owned_by_group(self, group_id: GroupId) -> bool:
        return (self.owner_kind is GroupOwnerKindEnum.GROUP
                and self.owner_id == group_id.value)

    def change_profile(self, name: str, description: str | None, operator_id: UserId) -> None:
        """改名称 / 描述；归档组仍允许（归档只冻结内容）。"""
        self._ensure_not_deleted()
        self.name = self._validate_name(name)
        self.description = description
        self._stamp(operator_id)

    def archive(self, operator_id: UserId) -> None:
        """归档：只冻结内容（建 / 改 / 执行 / 软删恢复 / 转移），管理操作不受影响。"""
        self._ensure_not_deleted()
        if self.is_archived:
            raise InvalidGroupStateException('组已归档')
        self.status = GroupStatusEnum.ARCHIVED
        self._stamp(operator_id)

    def change_access_policy(self, searchable: bool, join_mode: GroupJoinModeEnum,
                             operator_id: UserId) -> None:
        """修改发现与加入设置（两轴正交，可搜但暂不开放加入也合法）。"""
        self._ensure_not_deleted()
        self.searchable = searchable
        self.join_mode = join_mode
        self._stamp(operator_id)

    def ensure_accepts_join(self) -> None:
        """加入闸门：已解散 / 已归档 / 不开放加入时拒绝。"""
        if self.is_deleted:
            raise InvalidGroupStateException('组已解散，不能加入')
        if self.is_archived:
            raise InvalidGroupStateException('组已归档，暂不接受加入')
        if self.join_mode is GroupJoinModeEnum.DISABLED:
            raise GroupJoinDisabledException('该组未开放加入')

    def unarchive(self, operator_id: UserId) -> None:
        self._ensure_not_deleted()
        if not self.is_archived:
            raise InvalidGroupStateException('组未归档')
        self.status = GroupStatusEnum.ACTIVE
        self._stamp(operator_id)

    def transfer_owner(self, owner_kind: GroupOwnerKindEnum, owner_id: UUID,
                       operator_id: UserId) -> None:
        """改 owner principal。

        这里只做局部校验（不能 owner 自己）；owner 目标是否存在、用户是否为成员、
        owner 图是否成环由 `GroupOwnershipService` 用仓储校验。
        """
        self._ensure_not_deleted()
        if owner_kind is GroupOwnerKindEnum.GROUP and owner_id == self.id.value:
            raise GroupOwnerCycleException('组不能以自己为群主')
        self.owner_kind = owner_kind
        self.owner_id = owner_id
        self._stamp(operator_id)

    def reassign_owner(self, owner_kind: GroupOwnerKindEnum, owner_id: UUID,
                       operator_id: UserId) -> None:
        """系统清理改 owner（当前 owner 用户被彻底删除时）。

        与 `transfer_owner` 的区别是**允许已解散组**：组在回收站里仍应指向存活主体，
        否则恢复后会留下悬空 owner。业务转让一律走 `transfer_owner`。
        """
        if owner_kind is GroupOwnerKindEnum.GROUP and owner_id == self.id.value:
            raise GroupOwnerCycleException('组不能以自己为群主')
        self.owner_kind = owner_kind
        self.owner_id = owner_id
        self._stamp(operator_id)

    def dissolve(self, operator_id: UserId) -> None:
        """解散 = 软删；资源 / 成员 / 关系的级联由应用层在同一事务内编排。"""
        self._ensure_not_deleted()
        self.deleted_at = _now()
        self.deleted_by = operator_id
        self._stamp(operator_id)

    def restore(self, operator_id: UserId) -> None:
        """恢复：清删除痕迹，status 原样保留（是否「必须已删」由用例层判定）。"""
        self.deleted_at = None
        self.deleted_by = None
        self._stamp(operator_id)

    # ---- 供资源模块（工具等）调用的状态闸门 ----

    def ensure_content_mutable(self) -> None:
        """内容操作闸门：已删除或已归档的组不允许建 / 改 / 执行 / 软删恢复 / 转入转出。"""
        if self.is_deleted:
            raise InvalidGroupStateException('组已解散，不能修改内容')
        if self.is_archived:
            raise InvalidGroupStateException('组已归档，请先取消归档再修改内容')

    def ensure_accepts_inbound_share(self) -> None:
        """入向共享闸门：归档组不接收共享（归档可向外共享，但不能进来）。"""
        if self.is_deleted:
            raise InvalidGroupStateException('组已解散，不能接收共享')
        if self.is_archived:
            raise InvalidGroupStateException('归档组不接收共享')

    def ensure_transferable(self) -> None:
        """转移闸门：已删除或已归档的组不能作为转移的源或目标（内容冻结）。"""
        if self.is_deleted:
            raise InvalidGroupStateException('组已解散，不能转移')
        if self.is_archived:
            raise InvalidGroupStateException('组已归档，不能转移')

    def _ensure_not_deleted(self) -> None:
        if self.is_deleted:
            raise InvalidGroupStateException('组已解散')

    def _stamp(self, operator_id: UserId) -> None:
        self.updated_by = operator_id
        self.updated_at = _now()
