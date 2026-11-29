"""应用层功能权限门禁（组内 capability 由应用服务显式判定）。"""
import functools
import inspect

from app.collaboration.application.common.dto import CurrentUser
from app.collaboration.application.common.exceptions import (
    CollaborationPermissionDeniedException,
)


def requires_permission(*groups: str | tuple[str, ...]):
    """功能权限门禁：参数之间「或」、元组内「与」；超管旁路。

    空参定义期报错；被装饰方法须带名为 `current_user` 的参数。
    """
    if not groups:
        raise TypeError('requires_permission：至少要给一个权限码')

    def decorator(func):
        sig = inspect.signature(func)
        if 'current_user' not in sig.parameters:
            raise TypeError(
                f'{func.__qualname__} 用 @requires_permission 装饰，但缺少 current_user 参数')

        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            current_user = sig.bind(*args, **kwargs).arguments.get('current_user')
            if not isinstance(current_user, CurrentUser) or not current_user.has_permission(*groups):
                raise CollaborationPermissionDeniedException('权限不足')
            return await func(*args, **kwargs)

        return wrapper

    return decorator
