from app.core.exceptions import ErrorKindEnum
from app.iam.domain.shared.exceptions import IAMBusinessBaseException


class InvalidPreferenceKeyException(IAMBusinessBaseException):
    """偏好的 client / namespace / key 不合法（空、超长、含空白或控制字符）。"""
    code = 'IAM_PREFERENCE_KEY_INVALID'
    kind = ErrorKindEnum.VALIDATION


class InvalidPreferenceValueException(IAMBusinessBaseException):
    """偏好值不是合法 JSON，或序列化后超过单值大小上限。"""
    code = 'IAM_PREFERENCE_VALUE_INVALID'
    kind = ErrorKindEnum.VALIDATION
