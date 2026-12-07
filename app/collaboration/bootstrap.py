"""collaboration 模块的启动钩子：schema + 资源/权限目录 + 可靠事件 outbox。"""
from loguru import logger

from app.core import get_event_bus
from app.core.infrastructure import persistence
from app.collaboration.application.common.event_handlers import GROUP_AUTHZ_EVENTS
from app.collaboration.domain.group_resource_transfer.events import (
    GroupResourceTransferApproved,
)
from app.collaboration.interface.dependences import (
    get_group_authz,
    get_group_authz_projection_handler,
)
from app.iam.interface.python import (
    PermissionSurfaceEnum,
    RegisterPermissionReq,
    RegisterResourceReq,
    register_module_resources,
)

COLLABORATION_MODULE = 'collaboration'

COLLABORATION_RESOURCE_DECLARATIONS: list[RegisterResourceReq] = [
    RegisterResourceReq(
        module=COLLABORATION_MODULE,
        code='group',
        name='协作容器',
        permissions=[
            RegisterPermissionReq(action='create', name='创建协作组'),
            RegisterPermissionReq(action='read', name='使用协作容器'),
            RegisterPermissionReq(
                action='admin_read', name='查看协作组（管理侧）',
                surface=PermissionSurfaceEnum.ADMIN),
            RegisterPermissionReq(
                action='admin_restore', name='恢复已解散协作组',
                surface=PermissionSurfaceEnum.ADMIN),
            RegisterPermissionReq(
                action='admin_hard_delete', name='彻底删除已解散协作组',
                surface=PermissionSurfaceEnum.ADMIN),
        ],
    ),
]


async def bootstrap() -> None:
    """写入 ReBAC schema，并按代码声明幂等注册资源/权限目录与可靠事件 outbox。"""
    logger.info('写入 collaboration 授权引擎 schema')
    await get_group_authz().ensure_schema()

    logger.info('同步 collaboration 资源/权限目录（声明 {} 个资源）',
                len(COLLABORATION_RESOURCE_DECLARATIONS))
    await register_module_resources(
        COLLABORATION_MODULE, COLLABORATION_RESOURCE_DECLARATIONS)

    # 组授权领域事件：模块级联清理 / 引擎投影都走同一个模块 outbox（表随模块迁移）。
    collaboration_models = persistence.module_infra('collaboration', 'models')
    outbox_store = persistence.get_event_outbox_store(
        collaboration_models.CollaborationEventOutboxModel)
    bus = get_event_bus()
    projection_handler = get_group_authz_projection_handler()
    for event_type in GROUP_AUTHZ_EVENTS:
        bus.register_outbox(event_type, outbox_store)
        bus.subscribe(event_type, projection_handler)

    # 转移通过事件只供资源模块消费（搬移自己的行后回调 upsert）；
    # collaboration 侧没有投影订阅者，但必须登记 outbox 才能可靠投递。
    bus.register_outbox(GroupResourceTransferApproved, outbox_store)

    logger.info(
        '已登记 collaboration 可靠事件 outbox（{} 个授权事件）',
        len(GROUP_AUTHZ_EVENTS))
