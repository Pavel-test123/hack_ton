"""Схемы авторизации."""

from .auth_identity import AuthIdentity
from .auth_response import AuthResponse
from .login_request import LoginRequest
from .register_request import RegisterRequest
from .user_read import UserRead

__all__ = [
    "AuthIdentity",
    "AuthResponse",
    "LoginRequest",
    "RegisterRequest",
    "UserRead",
]
