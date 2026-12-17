"""iam 发布的共享枚举（对应模块 `domain/shared/enums.py` 放置位置）。"""
from enum import Enum


class DataScopeEnum(str, Enum):
    """数据范围（数据权限）——某用户能看/操作哪些数据。"""
    ALL = "all"                        # 不限（超管）
    DEPT = "dept"                      # 本部门
    DEPT_AND_CHILD = "dept_and_child"  # 本部门及子部门
    CUSTOM = "custom"                  # 指定部门（custom_dept_ids）
    SELF = "self"                      # 仅本人
