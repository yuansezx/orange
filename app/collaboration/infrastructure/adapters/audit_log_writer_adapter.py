"""审计写入防腐适配器：collaboration 调用方上下文 → monitor 公开写入 DTO。"""
from typing import Any

from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.common.ports import AuditLogWriterPort
from app.core.application.dto import RequestMeta
from app.monitor.interface.python.audit_log import (
    AuditLogReq as MonitorAuditLogReq,
    write_audit_log,
)


class AuditLogWriterAdapter(AuditLogWriterPort):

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
                    error_message: str | None = None) -> None:
        method = current_user.auth.method if current_user and current_user.auth else None
        api_key_id = (str(current_user.auth.api_key_id)
                      if current_user and current_user.auth
                      and current_user.auth.api_key_id else None)
        await write_audit_log(MonitorAuditLogReq(
            module='collaboration',
            resource=resource,
            action=action,
            summary=summary,
            target_type=target_type,
            target_id=target_id,
            target_name=target_name,
            operator_id=current_user.user_id if current_user else None,
            operator_username=current_user.username if current_user else None,
            operator_nickname=current_user.nickname if current_user else None,
            auth_method=method.value if method else None,
            api_key_id=api_key_id,
            result='success' if success else 'failure',
            error_code=error_code,
            error_message=error_message,
            request_id=request_meta.request_id if request_meta else None,
            ip=request_meta.ip if request_meta else None,
            user_agent=request_meta.user_agent if request_meta else None,
            detail=detail or {},
        ))
