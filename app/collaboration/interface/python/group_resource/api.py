"""组资源索引公开 Python API。

其他模块只从自己的 infrastructure adapter 调用；写操作应在调用方业务事务内完成
（同库时与资源行原子提交）。平台从不反向读取模块数据。
"""
from app.collaboration.application.group_resource.dto import (
    RemoveGroupResourceIn,
    UpsertGroupResourceIn,
)
from app.collaboration.domain.shared.value_objects import GroupId
from app.collaboration.interface.dependences import get_group_resource_app_service
from app.collaboration.interface.python.group_resource.schemas import (
    RemoveGroupResourceReq,
    UpsertGroupResourceReq,
)


async def upsert_group_resource(req: UpsertGroupResourceReq) -> None:
    """创建 / 更新资源引用；改名、转移组、恢复都走这里。"""
    await get_group_resource_app_service().upsert_resource(UpsertGroupResourceIn(
        group_id=GroupId(req.group_id),
        module_code=req.module_code,
        resource_type=req.resource_type,
        resource_id=req.resource_id,
        name=req.name,
        created_by=req.created_by,
        resource_created_at=req.resource_created_at,
        visibility=req.visibility,
    ))


async def remove_group_resource(req: RemoveGroupResourceReq) -> None:
    """资源软删后移除引用（幂等）。"""
    await get_group_resource_app_service().remove_resource(
        RemoveGroupResourceIn(**req.model_dump()))
