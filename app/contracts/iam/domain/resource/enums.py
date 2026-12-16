"""iam 资源契约枚举（原样抽自 `iam/domain/resource/enums.py`）。"""
from enum import Enum


class PermissionSurfaceEnum(str, Enum):
    """权限所属的面：管理侧 / 用户侧。

    `None`（字段可空）= 未标注：第三方模块未给，或 CUSTOM 权限未选。
    **不是「用户侧」**；`None` 与 `USER` 必须在过滤 / 分组时区分。
    """
    ADMIN = "admin"
    USER = "user"
