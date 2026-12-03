"""monitor 的 HTTP 路由汇总——对外唯一挂载单元。

**已知例外（2026-12-03）**：monitor 目前只有管理侧、没有用户侧，路由与权限码暂不套
`admin` 前缀（如 `monitor:audit_log:read`）。若后续造成误导，再统一为
`/api/monitor/admin/*` + `admin_*`。
"""
from fastapi import APIRouter

from app.monitor.interface.http.app_log.api import app_log_router
from app.monitor.interface.http.audit_log.api import audit_log_router
from app.monitor.interface.http.health.api import health_router
from app.monitor.interface.http.system.api import system_router

router = APIRouter()
router.include_router(health_router)
router.include_router(audit_log_router)
router.include_router(system_router)
router.include_router(app_log_router)
