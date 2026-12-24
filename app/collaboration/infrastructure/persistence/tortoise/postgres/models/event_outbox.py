from app.core.infrastructure.persistence.tortoise.models import EventOutboxModel


class CollaborationEventOutboxModel(EventOutboxModel):
    """collaboration 的可靠事件 outbox（表随模块迁移）。"""

    class Meta(EventOutboxModel.Meta):
        abstract = False
        table = 'collaboration_event_outbox'
