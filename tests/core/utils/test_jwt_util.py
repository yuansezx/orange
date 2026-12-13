import jwt
import pytest
from pydantic import BaseModel, ConfigDict

from app.core.utils.jwt_util import JWTUtil

SECRET = 'test-secret-key-0123456789abcdef'
OTHER_SECRET = 'other-secret-key-0123456789abcdef'


class Payload(BaseModel):
    model_config = ConfigDict(extra='ignore')

    sub: str


def test_roundtrip_dict() -> None:
    data = {'sub': 'user-1'}
    token = JWTUtil(SECRET).create_token(data)
    payload = JWTUtil(SECRET).get_payload(token)
    assert payload['sub'] == 'user-1'
    assert 'exp' in payload
    assert 'exp' not in data


def test_roundtrip_model() -> None:
    token = JWTUtil(SECRET).create_token(Payload(sub='user-1'))
    payload = JWTUtil(SECRET).get_payload(token, Payload)
    assert isinstance(payload, Payload)
    assert payload.sub == 'user-1'


def test_wrong_secret_is_rejected() -> None:
    token = JWTUtil(SECRET).create_token({'sub': 'user-1'})
    with pytest.raises(jwt.InvalidSignatureError):
        JWTUtil(OTHER_SECRET).get_payload(token)


def test_expired_token_is_rejected() -> None:
    token = JWTUtil(SECRET, token_expire_minutes=-1).create_token({'sub': 'user-1'})
    with pytest.raises(jwt.ExpiredSignatureError):
        JWTUtil(SECRET).get_payload(token)
