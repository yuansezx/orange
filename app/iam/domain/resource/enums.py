from enum import Enum


class SourceTypeEnum(str, Enum):
    """资源 / 权限的来源。

    `SYSTEM` = 代码声明（bootstrap 拥有，可对其做「声明没了就停用」的对账）；
    `CUSTOM` = 后台自建（对账不得触碰）。
    """
    SYSTEM = "system"
    CUSTOM = "custom"


class PermissionSurfaceEnum(str, Enum):
    """权限所属的面：管理侧 / 用户侧。

    `None`（字段可空）= 未标注：第三方模块未给，或 CUSTOM 权限未选。
    **不是「用户侧」**；`None` 与 `USER` 必须在过滤 / 分组时区分。
    """
    ADMIN = "admin"
    USER = "user"
