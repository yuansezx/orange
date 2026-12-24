import uuid

from app.core.domain.value_objects import EventId
from app.iam.domain.shared.value_objects import UserId


def test_wraps_uuid_and_reads_value() -> None:
    raw = uuid.uuid4()
    vo = UserId(raw)
    assert vo.value == raw
    assert str(vo) == str(raw)


def test_accepts_str_and_same_instance() -> None:
    raw = uuid.uuid4()
    assert UserId(str(raw)) == UserId(raw)
    vo = UserId(raw)
    assert UserId(vo) == vo


def test_serializes_as_bare_value() -> None:
    raw = uuid.uuid4()
    assert UserId(raw).model_dump() == raw
    assert UserId(raw).model_dump(mode='json') == str(raw)


def test_new_ids_are_uuid7() -> None:
    assert EventId.new().value.version == 7
