from enum import Enum


class ResourceShareTargetKindEnum(str, Enum):
    """资源共享受众类型。

    - `user`：个人只读（引擎 `viewer_user`）；
    - `group`：组只读，按目标组 `direct_view` 展开（引擎 `viewer_group`）。
    """
    USER = 'user'
    GROUP = 'group'
