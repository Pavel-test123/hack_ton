"""Пароли и подписанные токены доступа без внешних зависимостей."""

import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from ..schemas.auth.auth_identity import AuthIdentity
from .config import Settings

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 210_000


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


class TokenService:
    """Хеширует пароли и выпускает HMAC-подписанные токены."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        secret = settings.auth_secret or settings.api_token or "docflow-dev-secret"
        self._secret = secret.encode("utf-8")

    def hash_password(self, password: str) -> str:
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            _ITERATIONS,
        )
        return f"{_ALGORITHM}${_ITERATIONS}${_b64encode(salt)}${_b64encode(digest)}"

    def verify_password(self, password: str, stored: str) -> bool:
        try:
            algorithm, iterations, salt_b64, digest_b64 = stored.split("$", 3)
            if algorithm != _ALGORITHM:
                return False
            salt = _b64decode(salt_b64)
            expected = _b64decode(digest_b64)
            actual = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt,
                int(iterations),
            )
        except (ValueError, TypeError):
            return False
        return secrets.compare_digest(actual, expected)

    def create_token(self, identity: AuthIdentity) -> tuple[str, datetime]:
        expires_at = datetime.now(UTC) + timedelta(
            hours=max(1, self._settings.auth_token_ttl_hours)
        )
        payload: dict[str, Any] = {
            "sub": str(identity.user_id) if identity.user_id else None,
            "username": identity.username,
            "display_name": identity.display_name,
            "role": identity.role,
            "exp": int(expires_at.timestamp()),
        }
        encoded = _b64encode(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(
                "utf-8"
            )
        )
        signature = _b64encode(
            hmac.new(self._secret, encoded.encode("ascii"), hashlib.sha256).digest()
        )
        return f"{encoded}.{signature}", expires_at

    def resolve(self, token: str | None) -> AuthIdentity | None:
        """Возвращает пользователя по API-токену или пользовательскому токену."""
        if self._settings.api_token and token == self._settings.api_token:
            return AuthIdentity(username="api-user", role="admin")
        if not self._settings.api_token and not token:
            return AuthIdentity(username="local-user", role="user")
        if not token:
            return None

        payload = self._decode(token)
        if payload is None:
            return None
        username = payload.get("username")
        if not isinstance(username, str) or not username:
            return None
        subject = payload.get("sub")
        try:
            user_id = UUID(str(subject)) if subject else None
        except ValueError:
            return None
        display_name = payload.get("display_name")
        role = payload.get("role")
        return AuthIdentity(
            user_id=user_id,
            username=username,
            display_name=display_name if isinstance(display_name, str) else None,
            role=role if isinstance(role, str) else "user",
        )

    def _decode(self, token: str) -> dict[str, Any] | None:
        try:
            encoded, signature = token.split(".", 1)
            expected = _b64encode(
                hmac.new(
                    self._secret,
                    encoded.encode("ascii"),
                    hashlib.sha256,
                ).digest()
            )
            if not secrets.compare_digest(signature, expected):
                return None
            payload = json.loads(_b64decode(encoded))
        except (ValueError, TypeError, json.JSONDecodeError):
            return None
        if not isinstance(payload, dict):
            return None
        expires = payload.get("exp")
        if not isinstance(expires, int) or expires < int(datetime.now(UTC).timestamp()):
            return None
        return payload
