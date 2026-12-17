"""应用层功能权限门禁（薄包装：实现与判定语义在 `app.contracts.iam`，注入 collaboration 的拒绝异常）。"""
from app.collaboration.application.common.exceptions import (
    CollaborationPermissionDeniedException,
    CollaborationSessionRequiredException,
)
from app.contracts.iam import (
    requires_permission as _requires_permission,
    requires_session as _requires_session,
)


def requires_permission(*groups: str | tuple[str, ...]):
    """功能权限门禁（DNF：参数之间「或」、元组内「与」；超管旁路；空参定义期报错）。"""
    return _requires_permission(*groups, deny=CollaborationPermissionDeniedException)


def requires_session(func):
    """认证来源门禁：只允许交互式会话（`auth_method=session`）。"""
    return _requires_session(func, deny=CollaborationSessionRequiredException)
