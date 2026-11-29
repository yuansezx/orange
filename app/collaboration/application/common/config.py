"""应用层策略配置（组合根注入；domain / 仓储不读配置）。"""
from datetime import timedelta

from pydantic import BaseModel, ConfigDict


class GroupRelationRequestConfig(BaseModel):
    """参与关系请求的过期策略：pending 惰性过期，returned 不自动过期。"""
    model_config = ConfigDict(frozen=True)

    expire_after: timedelta = timedelta(days=7)
