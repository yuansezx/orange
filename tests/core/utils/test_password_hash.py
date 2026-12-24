from app.core.utils.password_hash import hash_password, verify_password


def test_hash_and_verify() -> None:
    hashed = hash_password('secret123')
    assert hashed != 'secret123'
    assert verify_password('secret123', hashed) is True
    assert verify_password('wrong-password', hashed) is False


def test_invalid_hash_returns_false() -> None:
    assert verify_password('secret123', 'not-a-bcrypt-hash') is False
