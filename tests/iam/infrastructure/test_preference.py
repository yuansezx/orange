import pytest

from app.iam.infrastructure.persistence.tortoise.postgres.models.preference import (
    PreferenceValueField,
)

JSON_VALUES = [
    'rail',
    '汉',
    '',
    None,
    True,
    False,
    0,
    1.5,
    [1, 'a', None],
    {'a': 1, 'b': ['x']},
]


@pytest.mark.parametrize('value', JSON_VALUES)
def test_preference_value_field_roundtrips_any_json(value) -> None:
    """顶层任意 JSON 值（尤其字符串 / null / 空串）写库编码与读库解码一致。"""
    field = PreferenceValueField()
    encoded = field.to_db_value(value, None)
    assert isinstance(encoded, str)
    assert field.to_python_value(encoded) == value
