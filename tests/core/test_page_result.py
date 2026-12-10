from app.core.utils.schemas import PageResult


def test_total_pages_is_zero_without_rows() -> None:
    assert PageResult[int](page=1, page_size=10, total=0).total_pages == 0


def test_total_pages_exact_division() -> None:
    assert PageResult[int](page=1, page_size=10, total=20).total_pages == 2


def test_total_pages_rounds_up() -> None:
    assert PageResult[int](page=1, page_size=10, total=21).total_pages == 3
