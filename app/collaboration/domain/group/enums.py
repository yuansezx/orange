from enum import Enum


class GroupSortFieldEnum(str, Enum):
    """group 列表允许排序的字段（白名单）。"""
    NAME = 'name'
    CREATED_AT = 'created_at'
    UPDATED_AT = 'updated_at'


class GroupCapabilityEnum(str, Enum):
    """group 角色矩阵中的 capability（角色只给能力，不带 data_scope）。"""

    # ---- 组本身 ----
    GROUP_VIEW = 'group_view'                          # 查看组信息 / 成员（guest+）
    GROUP_UPDATE = 'group_update'                      # 修改组信息（manager+）
    GROUP_MANAGE_MEMBERS = 'group_manage_members'      # 添加 / 移除 member（manager+）
    GROUP_MANAGE_MANAGERS = 'group_manage_managers'    # 任命 / 撤销 / 移除 manager（owner）
    GROUP_MANAGE_RELATIONS = 'group_manage_relations'  # 参与关系管理（manager+）
    GROUP_MANAGE_ACCESS = 'group_manage_access'        # 修改发现与加入设置（owner）
    GROUP_ARCHIVE = 'group_archive'                    # 归档（owner）
    GROUP_UNARCHIVE = 'group_unarchive'                # 取消归档（manager+）
    GROUP_DISSOLVE = 'group_dissolve'                  # 解散 = 软删（owner）
    GROUP_TRANSFER_OWNER = 'group_transfer_owner'      # 转让 owner（owner）
    GROUP_LEAVE = 'group_leave'                        # 退出（guest+；仅直接成员行可退出；owner 需先转让）

    # ---- 组内资源 ----
    RESOURCE_CREATE = 'resource_create'                # 创建（member+）
    RESOURCE_MANAGE_OWN = 'resource_manage_own'        # 改 / 执行 / 软删 / 恢复自己的（member+）
    RESOURCE_MANAGE_ANY = 'resource_manage_any'        # 改 / 执行 / 软删 / 恢复他人的（manager+）
    RESOURCE_SHARE = 'resource_share'                  # 资源级共享 / 撤销（manager+）
    RESOURCE_SHARE_GROUP = 'resource_share_group'      # 组级共享 / 撤销（manager+）
    RESOURCE_TRANSFER_INITIATE = 'resource_transfer_initiate'  # 发起转移（manager+）
    RESOURCE_TRANSFER_APPROVE = 'resource_transfer_approve'    # 审批转入（manager+）
    RESOURCE_COPY = 'resource_copy'                    # 复制 / 分享（manager+）
