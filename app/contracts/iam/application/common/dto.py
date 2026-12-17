"""iam 发布的身份快照（对应模块 `application/common/dto.py` 放置位置）。

这是消费侧标准模型，不是 iam 内部领域实体；模块 adapter 把 iam 响应映射为本模型，
之后 application / domain 直接使用。
"""
from pydantic import BaseModel, ConfigDict, Field

from app.contracts.iam.application.common.enums import AuthMethodEnum, UserTypeEnum
from app.contracts.iam.domain.shared.value_objects import (
    ApiKeyId,
    DataScopeSpec,
    DeptSummary,
    RoleSummary,
    UserId,
)


def _group_codes(group: str | tuple[str, ...]) -> tuple[str, ...]:
    """归一「与组」：裸码 = 单码组，元组 = 多码组。"""
    return (group,) if isinstance(group, str) else group


class AuthContext(BaseModel):
    """单次认证的上下文（来源 / 凭证）；不随用户快照缓存。"""
    model_config = ConfigDict(frozen=True)

    method: AuthMethodEnum
    api_key_id: ApiKeyId | None = None
    api_key_name: str | None = None


class CurrentUser(BaseModel):
    """iam 发布给消费方的当前用户快照（跨边界/跨进程的接口模型）。"""
    user_id: UserId
    username: str
    nickname: str
    user_type: UserTypeEnum
    # 解析好的数据范围（提供方算好；消费方直接用）
    data_scope_spec: DataScopeSpec
    roles: list[RoleSummary] | None = None
    # 所属部门快照：id + 名称 + 祖先链（供展示与 dept_and_child 可见性判定）
    dept: DeptSummary | None
    avatar_key: str | None = None
    permission_codes: list[str] | None = None
    # 单次认证上下文：每请求不同；跨边界时携带（缓存由提供方负责不落）
    auth: AuthContext | None = Field(default=None)

    def has_permission(self, *groups: str | tuple[str, ...]) -> bool:
        """功能权限判定（DNF）：**逗号分隔的参数之间「或」；元组内的权限码之间「与」**。

        超管为逃生舱，恒 True；空参是「无要求」，恒真。
        闸门 `requires_permission` 在定义期拒绝空参。
        """
        if self.user_type is UserTypeEnum.SUPER_ADMIN or not groups:
            return True
        granted = set(self.permission_codes or ())
        return any(
            all(code in granted for code in _group_codes(group)) for group in groups
        )
