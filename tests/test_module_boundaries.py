"""模块边界守卫：跨模块只经 `interface.python`，契约不反向依赖提供方。

静态 AST 扫描，不执行 import（能抓到函数内的延迟 import）。
"""
import ast
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1] / 'app'
NON_MODULE_DIRS = frozenset({'core', 'contracts'})
INNER_LAYERS = frozenset({'domain', 'application', 'interface'})
PUBLIC_API = 'interface.python'
FORBIDDEN_CONTRACT_DEPS = (
    'fastapi',
    'tortoise',
    'redis',
    'app.core.infrastructure',
)


def _is_under(name: str, prefix: str) -> bool:
    return name == prefix or name.startswith(f'{prefix}.')


def _module_dirs() -> dict[str, Path]:
    """app/ 下的业务模块：名字 → 解析后的真实目录（链接目录去重）。"""
    modules: dict[str, Path] = {}
    for child in sorted(APP_ROOT.iterdir()):
        if (not child.is_dir()
                or child.name in NON_MODULE_DIRS
                or child.name.startswith('__')):
            continue
        modules[child.name] = child.resolve()
    return modules


def _imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding='utf-8'))
    imported: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                continue
            if node.module:
                imported.append(node.module)
    return imported


def _layer(rel: Path) -> str:
    parts = rel.parts
    if parts == ('bootstrap.py',):
        return 'bootstrap'
    if parts[0] in INNER_LAYERS:
        return parts[0]
    if parts[0] == 'infrastructure':
        return 'infrastructure'
    return 'root'


def _module_files(module: str, root: Path):
    for path in sorted(root.rglob('*.py')):
        if '__pycache__' in path.parts:
            continue
        yield path, path.relative_to(root)


def test_cross_module_imports_only_via_public_python_api() -> None:
    modules = _module_dirs()
    assert modules, '没有发现任何业务模块'
    violations: list[str] = []
    for module, root in modules.items():
        for path, rel in _module_files(module, root):
            layer = _layer(rel)
            for name in _imported_modules(path):
                if not name.startswith('app.'):
                    continue
                provider = name.split('.')[1]
                if provider == 'core' or provider == 'contracts' or provider == module:
                    continue
                if layer in ('infrastructure', 'bootstrap'):
                    allowed = f'app.{provider}.{PUBLIC_API}'
                    if not _is_under(name, allowed):
                        violations.append(
                            f'{path}（{layer}）只能经 {allowed} 调用 {provider}，实际 import {name}')
                else:
                    violations.append(
                        f'{path}（{layer}）不得直接 import 其他模块：{name}')
    assert not violations, '\n'.join(violations)


def test_modules_do_not_import_own_contract() -> None:
    modules = _module_dirs()
    violations: list[str] = []
    for module, root in modules.items():
        own_contract = f'app.contracts.{module}'
        for path, _ in _module_files(module, root):
            for name in _imported_modules(path):
                if _is_under(name, own_contract):
                    violations.append(
                        f'{path} 是 {module} 提供方，不得 import 自己的契约 {name}')
    assert not violations, '\n'.join(violations)


def test_contract_packages_depend_only_on_core_and_contracts() -> None:
    violations: list[str] = []
    for path in sorted((APP_ROOT / 'contracts').rglob('*.py')):
        if '__pycache__' in path.parts:
            continue
        for name in _imported_modules(path):
            if (name.startswith('app.')
                    and not _is_under(name, 'app.core')
                    and not _is_under(name, 'app.contracts')):
                violations.append(f'{path} 不得依赖业务模块：{name}')
            for forbidden in FORBIDDEN_CONTRACT_DEPS:
                if _is_under(name, forbidden):
                    violations.append(f'{path} 不得依赖 {forbidden}：{name}')
    assert not violations, '\n'.join(violations)
