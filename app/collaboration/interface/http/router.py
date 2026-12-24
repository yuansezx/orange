"""collaboration 的 HTTP 路由汇总——对外唯一挂载单元。"""
from fastapi import APIRouter

from app.collaboration.interface.http.group.api import (
    admin_group_router,
    group_router,
)
from app.collaboration.interface.http.group_join_request.api import (
    discover_router,
    join_request_router as group_join_request_router,
)
from app.collaboration.interface.http.group_member.api import group_member_router
from app.collaboration.interface.http.group_relation.api import group_relation_router
from app.collaboration.interface.http.group_relation_request.api import (
    group_relation_request_router,
)
from app.collaboration.interface.http.group_resource.api import group_resource_router

router = APIRouter()
# `/groups/discover` 是静态段，必须先于 group_router 的 `/groups/{group_id}` 注册
router.include_router(discover_router)
router.include_router(group_router)
router.include_router(admin_group_router)
router.include_router(group_member_router)
router.include_router(group_join_request_router)
router.include_router(group_relation_router)
router.include_router(group_relation_request_router)
router.include_router(group_resource_router)
