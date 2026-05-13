from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import HTTPException

from swarm.api.auth.config import get_auth_config
from swarm.api.auth.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


@pytest.mark.unit
def test_hash_and_verify_password_round_trip():
    hashed = hash_password("S3cret!")
    assert verify_password("S3cret!", hashed) is True
    assert verify_password("wrong", hashed) is False


@pytest.mark.unit
def test_access_token_round_trip_carries_subject_and_role():
    token = create_access_token("user-123", "admin")
    payload = decode_access_token(token)
    assert payload["sub"] == "user-123"
    assert payload["role"] == "admin"
    assert payload["type"] == "access"


@pytest.mark.unit
def test_expired_token_raises_http_401():
    cfg = get_auth_config()
    expired = jwt.encode(
        {
            "sub": "u",
            "role": "user",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            "iat": datetime.now(timezone.utc) - timedelta(minutes=10),
            "type": "access",
        },
        cfg.jwt_secret_key,
        algorithm=cfg.jwt_algorithm,
    )
    with pytest.raises(HTTPException) as exc:
        decode_access_token(expired)
    assert exc.value.status_code == 401
