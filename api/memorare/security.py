"""Password hashing (Argon2id) and signed access tokens (JWT, HS256)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Argon2id hash with the library's recommended parameters."""
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Constant-time check; never raises on a wrong or malformed hash."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def create_token(user_id: int, secret: str, ttl: timedelta, now: datetime | None = None) -> str:
    """Signed token whose subject is the user id."""
    issued = now or datetime.now(UTC)
    return jwt.encode({"sub": str(user_id), "iat": issued, "exp": issued + ttl}, secret, algorithm="HS256")


def read_token(token: str, secret: str) -> int | None:
    """User id of a valid token, or None for anything invalid or expired."""
    try:
        claims = jwt.decode(token, secret, algorithms=["HS256"], options={"require": ["sub", "exp"]})
        return int(claims["sub"])
    except (jwt.PyJWTError, ValueError):
        return None
