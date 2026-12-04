"""Схемы авторизации."""

from .auth_identity import AuthIdentity
from .auth_response import AuthResponse
from .login_request import LoginRequest
from .user_read import UserRead

__all__ = [
    "AuthIdentity",
    "AuthResponse",
    "LoginRequest",
    "UserRead",
]
