import pytest

from app.iam.domain.preference.entities import (
    PREFERENCE_VALUE_MAX_BYTES,
    UserPreference,
)
from app.iam.domain.preference.exceptions import (
    InvalidPreferenceKeyException,
    InvalidPreferenceValueException,
)
from tests.factories import NOW, make_preference


def test_components_are_trimmed_and_validated() -> None:
    pref = make_preference(client=' web ', namespace=' tools ', key=' page-size ')
    assert (pref.client, pref.namespace, pref.key) == ('web', 'tools', 'page-size')

    with pytest.raises(InvalidPreferenceKeyException):
        make_preference(client='')
    with pytest.raises(InvalidPreferenceKeyException):
        make_preference(namespace='x' * 65)
    with pytest.raises(InvalidPreferenceKeyException):
        make_preference(key='has space')
    with pytest.raises(InvalidPreferenceKeyException):
        make_preference(client='x' * 33)


def test_value_is_normalized_json() -> None:
    pref = make_preference(value=('a', 1))
    assert pref.value == ['a', 1]


def test_value_size_is_limited_in_utf8_bytes() -> None:
    # 中文字符占 3 字节：按字节而不是字符数计（字符串 JSON 序列化另含两侧引号 2 字节）
    limit_chars = (PREFERENCE_VALUE_MAX_BYTES - 2) // 3
    make_preference(value='汉' * limit_chars)
    with pytest.raises(InvalidPreferenceValueException):
        make_preference(value='汉' * (limit_chars + 1))


def test_non_json_value_is_rejected() -> None:
    with pytest.raises(InvalidPreferenceValueException):
        make_preference(value=float('nan'))
    with pytest.raises(InvalidPreferenceValueException):
        make_preference(value={1, 2})


def test_change_value_updates_timestamp_and_keeps_identity() -> None:
    pref = make_preference(value=1)
    original_created_at = pref.created_at
    pref.change_value({'width': 200}, NOW.replace(year=2027))
    assert pref.value == {'width': 200}
    assert pref.created_at == original_created_at
    assert pref.updated_at == NOW.replace(year=2027)
    with pytest.raises(InvalidPreferenceValueException):
        UserPreference.normalize_value('x' * (PREFERENCE_VALUE_MAX_BYTES + 1))
