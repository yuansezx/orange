"""应用层鉴权装饰器（薄包装：实现与判定语义在 `app.contracts.iam`，这里注入 monitor 的拒绝异常）。"""
from app.contracts.iam import requires_permission as _requires_permission
from app.monitor.application.common.exceptions import MonitorPermissionDeniedException


def requires_permission(*groups: str | tuple[str, ...]):
    """功能权限门禁（DNF：参数之间「或」、元组内「与」；超管旁路；空参定义期报错）。"""
    return _requires_permission(*groups, deny=MonitorPermissionDeniedException)
