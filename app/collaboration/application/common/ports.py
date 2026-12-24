from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID

from app.collaboration.application.common.dto import UserRefOut
from app.collaboration.domain.group.enums import GroupCapabilityEnum
from app.collaboration.domain.group_resource.enums import ResourcePermissionEnum
from app.collaboration.domain.shared.enums import (
    GroupOwnerKindEnum,
    GroupRelationRoleEnum,
    GroupRoleEnum,
    GroupVisibilityEnum,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.contracts.iam import CurrentUser, UserId
from app.core.application.dto import RequestMeta
from app.core.exceptions import InfrastructureBaseException


class AuthenticationPort(ABC):
    """token → 当前用户；实现方负责对接 iam 并翻译异常。"""

    @abstractmethod
    async def authenticate(self, token: str) -> CurrentUser: ...


class UserDirectoryPort(ABC):
    """批量用户展示信息（跨模块只读，按页批量解析，避免 N+1）。"""

    @abstractmethod
    async def get_users(self, user_ids: list[UserId]) -> list[UserRefOut]: ...

    @abstractmethod
    async def get_super_admin_id(self) -> UserId | None:
        """平台超管 id；用于用户彻底删除后无人可接的组 owner 兜底。"""


class AuditLogWriterPort(ABC):
    """审计日志写入端口（调用方语言：操作人 + 请求上下文 + 业务事件）。

    业务数据变更场景在业务事务内调用，保证审计与业务原子提交。
    """

    @abstractmethod
    async def write(self, *,
                    resource: str, action: str, summary: str,
                    current_user: CurrentUser | None = None,
                    request_meta: RequestMeta | None = None,
                    target_type: str | None = None,
                    target_id: str | None = None,
                    target_name: str | None = None,
                    detail: dict[str, Any] | None = None,
                    success: bool = True,
                    error_code: str | None = None,
                    error_message: str | None = None) -> None: ...


class GroupAuthzException(InfrastructureBaseException):
    """授权引擎调用失败。

    组授权是 fail-closed：引擎不可用时不降级，直接报错。
    """


class GroupAuthzPort(ABC):
    """group / resource 的 ReBAC 引擎端口。

    事实源在 DB，引擎是派生索引；这里只读写引擎，不做本地角色矩阵。
    跨模块公开 API 不直接暴露本端口，由 `interface/python` 包装。
    """

    # ---------------- schema / 读 ----------------

    @abstractmethod
    async def ensure_schema(self) -> None:
        """幂等写入 collaboration 持有的 schema。"""

    @abstractmethod
    async def can(self, user_id: UserId, group_id: GroupId,
                  capability: GroupCapabilityEnum) -> bool:
        """用户是否具备组内的具体能力（能力名即引擎 permission）。"""

    @abstractmethod
    async def resolve_role(self, user_id: UserId,
                           group_id: GroupId) -> GroupRoleEnum | None:
        """按 owner → manager → member → guest 查最强有效角色（仅展示）。"""

    @abstractmethod
    async def list_group_ids(self, user_id: UserId,
                             capability: GroupCapabilityEnum) -> set[GroupId]:
        """用户具备某能力的组（LookupResources）。"""

    @abstractmethod
    async def list_group_ids_by_role(self, user_id: UserId,
                                     role: GroupRoleEnum) -> set[GroupId]:
        """用户的某档有效角色所在组（含派生、多层）。"""

    @abstractmethod
    async def list_direct_group_ids(self, user_id: UserId) -> set[GroupId]:
        """用户具有**直接角色**的组（`direct_view`，不含派生）。"""

    @abstractmethod
    async def participants(self, group_id: GroupId) -> set[UserId]:
        """组成员的有效参与者闭包（`participant = is_guest`）。"""

    @abstractmethod
    async def can_resource(self, user_id: UserId, *,
                           module_code: str, resource_type: str,
                           resource_id: UUID,
                           permission: ResourcePermissionEnum) -> bool:
        """用户能否查看 / 编辑某资源。"""

    @abstractmethod
    async def list_allowed_resources(
            self, user_id: UserId, *, module_code: str, resource_type: str,
            permission: ResourcePermissionEnum) -> set[UUID]:
        """用户在某模块资源类型下具备权限的资源 id 集合。"""

    # ---------------- 写（在调用方事务内同步写；失败即回滚） ----------------

    @abstractmethod
    async def set_group_owner(
            self, group_id: GroupId, owner_kind: GroupOwnerKindEnum,
            owner_id: UUID) -> None:
        """替换 owner principal（建组 / 转让）：读出现有 owner 边，删除后写新。"""

    @abstractmethod
    async def set_group_member(self, group_id: GroupId, user_id: UserId,
                               role: GroupRoleEnum | None) -> None:
        """写直接成员角色；`None` = 移除。只清理 guest/member/manager 直接边。"""

    @abstractmethod
    async def set_group_relation(
            self, source_group_id: GroupId, target_group_id: GroupId,
            role: GroupRelationRoleEnum | None) -> None:
        """写参与关系上限；`None` = 移除。替换 guest/member/manager_source 三种边。"""

    @abstractmethod
    async def sync_group_resource(
            self, *, group_id: GroupId, previous_group_id: GroupId | None,
            module_code: str, resource_type: str, resource_id: UUID,
            created_by: UserId, previous_created_by: UserId | None,
            visibility: GroupVisibilityEnum) -> None:
        """同步资源归属 / 创建者 / 可见性关系（`visible_to_*`）；
        显式共享的 `viewer_user` / `viewer_group` 不在此处增删。"""

    @abstractmethod
    async def sync_resource_shares(
            self, *, module_code: str, resource_type: str, resource_id: UUID,
            user_ids: set[UserId], group_ids: set[GroupId]) -> None:
        """按当前共享事实重写 `viewer_user` / `viewer_group` 边（幂等、可乱序）。"""

    @abstractmethod
    async def remove_group_resource(self, *, module_code: str,
                                    resource_type: str,
                                    resource_id: UUID) -> None:
        """删除资源的全部引擎关系（幂等）。"""

    @abstractmethod
    async def delete_group(self, group_id: GroupId, *,
                           purge_resources: bool = False) -> None:
        """删除该组作为 group resource / group subject 的全部关系。

        `purge_resources=True`（仅硬删）：同时删除 `resource` 对象上以该组为
        subject 的边（owner_group / visible_to_* / viewer_group），保证硬删后
        引擎中不再存在该组的任何引用；解散保持默认 `False`，以便恢复后资源关系可复活。
        """

    @abstractmethod
    async def delete_user(self, user_id: UserId) -> None:
        """删除引擎中以该用户为 subject 的全部关系（幂等）。

        覆盖组 owner / 直接成员 / 资源 creator / viewer_user。
        用户被彻底删除后的兜底清理：没有 DB 行可供投影收敛的边（如 creator）靠它移除。
        """
