"""异常 code 契约：全局唯一、命名空间前缀、kind 合法。

约定：`<MODULE>_<业务概念>_<条件>`；模块级通用错误允许 `<MODULE>_<条件>`。
"""
import importlib
import pkgutil
import re

from app.core.exceptions import BusinessBaseException, ErrorKindEnum

PLATFORM_MODULES = ('app.core', 'app.iam', 'app.monitor', 'app.collaboration')
CODE_PATTERN = re.compile(r'^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+$')
CODE_NAMESPACES = {'IAM', 'MONITOR', 'COLLABORATION'}


def _import_platform_modules() -> None:
    for module_name in PLATFORM_MODULES:
        module = importlib.import_module(module_name)
        for info in pkgutil.walk_packages(module.__path__, f'{module_name}.'):
            importlib.import_module(info.name)


def _is_platform_module(cls: type) -> bool:
    """只检查平台模块定义的异常；链接进来的非平台模块（如 tools）有自持命名空间。"""
    module = cls.__module__
    return any(
        module == name or module.startswith(f'{name}.')
        for name in PLATFORM_MODULES)


def _business_exceptions() -> list[type[BusinessBaseException]]:
    found: list[type[BusinessBaseException]] = []
    stack = list(BusinessBaseException.__subclasses__())
    while stack:
        cls = stack.pop()
        stack.extend(cls.__subclasses__())
        if cls.__name__.endswith('BusinessBaseException'):
            continue
        if not _is_platform_module(cls):
            continue
        found.append(cls)
    return found


def test_exception_codes_are_unique_and_namespaced() -> None:
    _import_platform_modules()
    exceptions = _business_exceptions()
    assert exceptions, '没有发现任何业务异常子类'

    seen: dict[str, str] = {}
    for cls in exceptions:
        code = cls.__dict__.get('code')
        assert isinstance(code, str) and code, f'{cls.__name__} 必须定义自己的 code'
        assert CODE_PATTERN.match(code), f'{cls.__name__} 的 code 不符合命名：{code}'
        namespace = code.split('_', 1)[0]
        assert namespace in CODE_NAMESPACES, (
            f'{cls.__name__} 的 code 命名空间未知：{code}')
        assert isinstance(cls.kind, ErrorKindEnum), f'{cls.__name__} 的 kind 非法'
        assert code not in seen, f'code 重复：{code}（{seen[code]} / {cls.__name__}）'
        seen[code] = cls.__name__
