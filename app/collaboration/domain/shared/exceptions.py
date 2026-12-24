from app.core.exceptions import BusinessBaseException


class CollaborationBusinessBaseException(BusinessBaseException):
    """collaboration 业务异常根——domain 与 application 共用。"""
