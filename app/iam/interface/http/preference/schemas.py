"""用户偏好 HTTP schema。"""
from app.iam.application.preference.dto import (
    DeletePreferencesIn,
    GetPreferencesIn,
    PreferenceOut,
    SetPreferenceIn,
)


class GetPreferencesReq(GetPreferencesIn):
    """我的偏好查询参数（按 client / namespace 过滤）。"""


class DeletePreferencesReq(DeletePreferencesIn):
    """清除偏好参数（client / namespace / key；全部省略 = 清空全部）。"""


class SetPreferenceReq(SetPreferenceIn):
    """设置单条偏好请求（线格式同 DTO）。"""


class PreferenceResp(PreferenceOut):
    """偏好响应。"""
