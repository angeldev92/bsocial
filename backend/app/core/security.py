"""Password hashing, JWT issuing/verification and secret encryption.

Passwords use scrypt (memory-hard, part of the standard library) so there is no
dependency on bcrypt's 72-byte truncation behaviour. JWTs are HS256 and are
signed/verified with hmac from the standard library.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.core.errors import UnauthorizedError

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_MAXMEM = 64 * 1024 * 1024
_MIN_PASSWORD_LENGTH = 10
_MAX_PASSWORD_LENGTH = 128


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64d(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def validate_password_strength(password: str) -> None:
    from app.core.errors import ValidationError

    if len(password) < _MIN_PASSWORD_LENGTH:
        raise ValidationError(f"Password must be at least {_MIN_PASSWORD_LENGTH} characters long")
    if len(password) > _MAX_PASSWORD_LENGTH:
        raise ValidationError(f"Password must be at most {_MAX_PASSWORD_LENGTH} characters long")
    if password.strip() != password:
        raise ValidationError("Password must not start or end with whitespace")
    classes = sum(
        [
            any(c.islower() for c in password),
            any(c.isupper() for c in password),
            any(c.isdigit() for c in password),
            any(not c.isalnum() for c in password),
        ]
    )
    if classes < 3:
        raise ValidationError("Password must mix upper case, lower case, digits or symbols (at least 3 of 4)")


def hash_password(password: str) -> str:
    validate_password_strength(password)
    salt = os.urandom(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=32,
        maxmem=_SCRYPT_MAXMEM,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64e(salt)}${_b64e(derived)}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        algorithm, n, r, p, salt, digest = stored.split("$")
    except ValueError:
        return False
    if algorithm != "scrypt":
        return False
    try:
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=_b64d(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(_b64d(digest)),
            maxmem=_SCRYPT_MAXMEM,
        )
    except (ValueError, MemoryError):
        return False
    return hmac.compare_digest(derived, _b64d(digest))


def random_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def token_fingerprint(token: str) -> str:
    """Store only a hash of bearer-style tokens (refresh, email, reset)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _jwt_secret() -> bytes:
    return settings.secret_key.encode("utf-8")


def encode_jwt(payload: dict[str, Any], *, ttl_seconds: int) -> str:
    now = int(time.time())
    body = {**payload, "iat": now, "exp": now + ttl_seconds, "jti": secrets.token_urlsafe(12)}
    header = {"alg": "HS256", "typ": "JWT"}
    segments = [
        _b64e(json.dumps(header, separators=(",", ":")).encode()),
        _b64e(json.dumps(body, separators=(",", ":")).encode()),
    ]
    signing_input = ".".join(segments).encode()
    signature = hmac.new(_jwt_secret(), signing_input, hashlib.sha256).digest()
    segments.append(_b64e(signature))
    return ".".join(segments)


def decode_jwt(token: str, *, expected_type: str = "access") -> dict[str, Any]:
    try:
        header_b64, payload_b64, signature_b64 = token.split(".")
    except ValueError as exc:
        raise UnauthorizedError("Malformed token") from exc
    signing_input = f"{header_b64}.{payload_b64}".encode()
    expected = hmac.new(_jwt_secret(), signing_input, hashlib.sha256).digest()
    try:
        provided = _b64d(signature_b64)
    except Exception as exc:  # noqa: BLE001 - malformed base64
        raise UnauthorizedError("Malformed token") from exc
    if not hmac.compare_digest(expected, provided):
        raise UnauthorizedError("Invalid token signature")
    try:
        payload = json.loads(_b64d(payload_b64))
    except Exception as exc:  # noqa: BLE001
        raise UnauthorizedError("Malformed token") from exc
    if payload.get("typ") != expected_type:
        raise UnauthorizedError("Wrong token type")
    if int(payload.get("exp", 0)) < int(time.time()):
        raise UnauthorizedError("Token expired")
    return payload


def access_token_for(user_id: str, session_id: str, role: str) -> tuple[str, int]:
    ttl = settings.access_token_ttl_minutes * 60
    token = encode_jwt({"sub": user_id, "sid": session_id, "role": role, "typ": "access"}, ttl_seconds=ttl)
    return token, ttl


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    expires_in: int
    refresh_token: str
    refresh_expires_in: int


def _fernet() -> Fernet:
    key = hashlib.sha256(settings.secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_secret(value: str) -> str | None:
    try:
        return _fernet().decrypt(value.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return None
