"""可靠事件 outbox 的 DONE 行清理：按行数上限裁剪，只动 DONE。

限行数的动机是成本（行数太多带来扫描 / 存储压力），不是保留窗口：
- 排障窗口随流量漂移，但在当前量级下 DONE 行会长期保留，足够回看；
- DEAD 是故障现场，永远不自动删，等死信查询 / 重放工具落地后再定保留策略。
"""
import asyncio

from loguru import logger

from app.core.domain.event_bus import EventBus
from app.core.domain.event_outbox import EventOutboxStore
from app.core.infrastructure.settings import EventsConfig


class EventOutboxCleanupWorker:
    """自主驱动的常驻任务：把各 outbox 表的 DONE 行裁到行数上限。

    - 遍历 `bus.outbox_stores()`（按 store 实例去重），不需要认识具体模块；
    - 按最旧优先分批删，单批行数有界，避免长事务；
    - 多副本各跑一份安全（条件删除幂等），代价是重复劳动。
    """

    def __init__(self, bus: EventBus, config: EventsConfig) -> None:
        self._bus = bus
        self._config = config
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name='outbox-cleanup')

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _run(self) -> None:
        while True:
            try:
                await self.run_once()
            except Exception:
                logger.exception('outbox DONE 行清理失败')
            await asyncio.sleep(self._config.outbox_cleanup_interval_seconds)

    async def run_once(self) -> None:
        keep_rows = self._config.outbox_done_max_rows
        if keep_rows <= 0:
            return
        for store in self._bus.outbox_stores():
            try:
                deleted = await self._trim_store(store, keep_rows)
            except Exception:
                # 单张表失败不阻断其他表；下一轮重试
                logger.exception('outbox DONE 行清理失败：{}', store.name)
                continue
            if deleted:
                logger.info('outbox DONE 行清理：{} 删除 {} 条', store.name, deleted)

    async def _trim_store(self, store: EventOutboxStore, keep_rows: int) -> int:
        batch = self._config.outbox_cleanup_batch_size
        deleted = 0
        while True:
            count = await store.trim_done(keep_rows, batch)
            deleted += count
            if count < batch:
                return deleted
            # 让出事件循环，避免一次性长时间占用数据库
            await asyncio.sleep(0)
