"""collaboration 模块的启动钩子：注册资源/权限目录 + 可靠事件 outbox。"""
from loguru import logger

from app.core import get_event_bus
from app.core.infrastructure import persistence
from app.collaboration.domain.group.events import GroupDissolved
from app.iam.interface.python import (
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
        ],
    ),
]


async def bootstrap() -> None:
    """按代码声明幂等注册资源/权限目录，并登记可靠事件 outbox。"""
    logger.info('同步 collaboration 资源/权限目录（声明 {} 个资源）',
                len(COLLABORATION_RESOURCE_DECLARATIONS))
    await register_module_resources(
        COLLABORATION_MODULE, COLLABORATION_RESOURCE_DECLARATIONS)

    # 组解散 → 模块级联清理；at-least-once，与解散同事务写 outbox
    collaboration_models = persistence.module_infra('collaboration', 'models')
    get_event_bus().register_outbox(
        GroupDissolved,
        persistence.get_event_outbox_store(
            collaboration_models.CollaborationEventOutboxModel),
    )
    logger.info('已登记 collaboration 可靠事件 outbox（GroupDissolved）')
