"""iam 发布的权限门禁语义（对应模块 `application/common/decorators.py` 放置位置）。

**拒绝异常由调用方注入**：各模块保持自己的错误码命名空间。
约定：被装饰方法必须带名为 `current_user` 的参数（按名绑定）。
"""
import functools
import inspect

from app.contracts.iam.application.common.dto import CurrentUser
from app.contracts.iam.application.common.enums import AuthMethodEnum


def requires_permission(*groups: str | tuple[str, ...], deny: type[Exception]):
    """功能权限门禁（超管旁路由 `CurrentUser.has_permission` 兜住）。

    **逗号分隔的参数之间「或」；元组内的权限码之间「与」**（DNF）。
    **空参定义期报错**：空的「要求」几乎必是漏填码；被装饰方法须带 `current_user` 参数。
    `deny` 为拒绝时抛出的异常类（由调用方注入）。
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
                raise deny('权限不足')
            return await func(*args, **kwargs)

        return wrapper

    return decorator


def requires_session(func, *, deny: type[Exception]):
    """认证来源门禁：只允许交互式会话（`auth_method=session`）。

    被装饰方法须带名为 `current_user` 的参数（缺参数定义期报错）。
    `deny` 为拒绝时抛出的异常类（由调用方注入）。
    """
    sig = inspect.signature(func)
    if 'current_user' not in sig.parameters:
        raise TypeError(
            f'{func.__qualname__} 用 @requires_session 装饰，但缺少 current_user 参数')

    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        current_user = sig.bind(*args, **kwargs).arguments.get('current_user')
        if (not isinstance(current_user, CurrentUser)
                or current_user.auth is None
                or current_user.auth.method is not AuthMethodEnum.SESSION):
            raise deny('该操作仅限交互式会话')
        return await func(*args, **kwargs)

    return wrapper
