from app.core.utils.validators import check_unique


def test_none_means_unique() -> None:
    assert check_unique(None) is True


def test_without_exclude_means_conflict() -> None:
    assert check_unique('user-1') is False


def test_same_id_is_allowed() -> None:
    assert check_unique('user-1', 'user-1') is True


def test_other_id_is_conflict() -> None:
    assert check_unique('user-1', 'user-2') is False
