from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID

from app.core.application.dto import RequestMeta
from app.collaboration.application.common.dto import CurrentUser, UserRefOut


class AuthenticationPort(ABC):
    """token → 当前用户；实现方负责对接 iam 并翻译异常。"""

    @abstractmethod
    async def authenticate(self, token: str) -> CurrentUser: ...


class UserDirectoryPort(ABC):
    """批量用户展示信息（跨模块只读，按页批量解析，避免 N+1）。"""

    @abstractmethod
    async def get_users(self, user_ids: list[UUID]) -> list[UserRefOut]: ...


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
