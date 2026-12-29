"""iam 的 HTTP 路由汇总——对外**唯一挂载单元**。

app 工厂按 `core.modules` 动态 include 本模块；路由本体在各自的 `{resource}/api.py`。
管理侧统一挂在 `admin_router`（`/api/iam/admin/*`）：它是一个独立对象，未来可整块
挂到独立 admin app，不影响 application / domain。
"""
from fastapi import APIRouter

from app.iam.interface.http.api_key.api import admin_api_key_router, self_api_key_router
from app.iam.interface.http.auth.api import auth_router
from app.iam.interface.http.dept.api import admin_dept_router, dept_router
from app.iam.interface.http.preference.api import self_preference_router
from app.iam.interface.http.resource.api import admin_permission_router, admin_resource_router
from app.iam.interface.http.role.api import admin_role_router
from app.iam.interface.http.session.api import admin_session_router
from app.iam.interface.http.user.api import admin_user_router, user_router

router = APIRouter()

# 用户侧 / 自助 / 公开
router.include_router(auth_router)
router.include_router(user_router)
router.include_router(dept_router)
router.include_router(self_api_key_router)
router.include_router(self_preference_router)

# 管理侧
admin_router = APIRouter(prefix='/admin')
admin_router.include_router(admin_user_router)
admin_router.include_router(admin_dept_router)
admin_router.include_router(admin_role_router)
admin_router.include_router(admin_resource_router)
admin_router.include_router(admin_permission_router)
admin_router.include_router(admin_session_router)
admin_router.include_router(admin_api_key_router)
router.include_router(admin_router)
