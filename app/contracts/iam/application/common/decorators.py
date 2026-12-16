"""应用层鉴权装饰器工厂（功能权限 / 认证来源）。

原样抽自 `iam/application/common/decorators.py`；差异是**拒绝异常由调用方注入**
（保持各模块自己的错误码命名空间，iam 传 iam 的异常，模块传模块的异常）。

约定：被装饰方法必须带名为 `current_user` 的 `CurrentUser` 参数（按名绑定）。
数据权限（能否操作某具体资源）随调用而异、需查库，不在装饰器覆盖范围内。
"""
import functools
import inspect

from app.contracts.iam.domain.current_user.entities import CurrentUser
from app.contracts.iam.domain.shared.enums import AuthMethodEnum


def requires_permission(*groups: str | tuple[str, ...], deny: type[Exception]):
    """功能权限门禁（超管旁路由 `CurrentUser.has_permission` 兜住）。

    **逗号分隔的参数之间「或」；元组内的权限码之间「与」**（DNF）。例：
      `requires_permission('a', 'b', deny=E)`         ⇔ a ∨ b
      `requires_permission(('a', 'b'), 'c', deny=E)`  ⇔ (a ∧ b) ∨ c

    **空参定义期报错**：空的「要求」= 不需要任何权限 = 等同于不装饰，几乎必是漏填码的 bug；
    且「看着被保护、其实全放行」是最危险的静默漏洞，故在此挡下。此与 `CurrentUser.has_permission`
    的空真**有意不对称**（谓词问「是否满足要求」，闸门表达「这是一条要求」）。

    被装饰方法须带名为 `current_user` 的参数（缺参数定义期报错）。
    `deny` 为拒绝时抛出的异常类（由调用方注入，如模块的 `*PermissionDeniedException`）。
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

    用于敏感账户操作（API Key / 会话管理等），防止泄露的 API Key 给自己续命或管理其他凭据。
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
