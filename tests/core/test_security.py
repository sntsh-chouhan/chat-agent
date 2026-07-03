import jwt
import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    hashed = hash_password("s3cr3t!")
    assert hashed != "s3cr3t!"
    assert verify_password("s3cr3t!", hashed)
    assert not verify_password("wrong", hashed)


def test_access_token_roundtrip():
    token = create_access_token(user_id="abc", email="a@b.com", roles=["admin"], department_id="dept-1")
    payload = decode_access_token(token)

    assert payload["sub"] == "abc"
    assert payload["email"] == "a@b.com"
    assert payload["roles"] == ["admin"]
    assert payload["department_id"] == "dept-1"
    assert payload["type"] == "access"


def test_decode_rejects_tampered_token():
    token = create_access_token(user_id="abc", email="a@b.com", roles=[], department_id=None)
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")

    with pytest.raises(jwt.PyJWTError):
        decode_access_token(tampered)


def test_opaque_token_is_random_and_hash_is_deterministic():
    token_a = generate_opaque_token()
    token_b = generate_opaque_token()

    assert token_a != token_b
    assert hash_opaque_token(token_a) == hash_opaque_token(token_a)
    assert hash_opaque_token(token_a) != hash_opaque_token(token_b)
