import sys
import types
from types import SimpleNamespace

import pytest

from app.core.infrastructure.persistence.tortoise import tortoise_backend


def _fake_module(monkeypatch: pytest.MonkeyPatch, name: str, **attrs) -> None:
    module = types.ModuleType(f'app.{name}')
    for key, value in attrs.items():
        setattr(module, key, value)
    monkeypatch.setitem(sys.modules, f'app.{name}', module)


def test_module_connection_none_when_missing_or_explicit_none(
        monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_module(monkeypatch, '_test_no_attr')
    _fake_module(monkeypatch, '_test_none', DB_CONNECTION=None)

    assert tortoise_backend.module_connection('_test_no_attr') is None
    assert tortoise_backend.module_connection('_test_none') is None


def test_build_apps_skips_modules_without_persistence(
        monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_module(monkeypatch, '_test_db', DB_CONNECTION='default')
    _fake_module(monkeypatch, '_test_no_db')
    fake_settings = SimpleNamespace(
        modules=['_test_db', '_test_no_db'],
        persistence=SimpleNamespace(
            orm='tortoise',
            connections={'default': {'backend': 'postgres'}},
        ),
    )
    monkeypatch.setattr(tortoise_backend, 'CORE_SETTINGS', fake_settings)

    apps = tortoise_backend._build_apps()

    assert set(apps) == {'_test_db'}
    assert apps['_test_db'] == {
        'models': [
            'app._test_db.infrastructure.persistence.tortoise.postgres.models',
            'aerich.models',
        ],
        'default_connection': 'default',
    }


def test_get_in_transaction_rejects_module_without_persistence(
        monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_module(monkeypatch, '_test_no_db')

    with pytest.raises(RuntimeError, match='未声明持久化连接'):
        tortoise_backend.get_in_transaction('_test_no_db')
    assert callable(tortoise_backend.get_in_transaction())
