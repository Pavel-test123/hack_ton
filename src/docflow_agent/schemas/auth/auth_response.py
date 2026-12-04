"""Ответ на вход или регистрацию."""

from datetime import datetime

from pydantic import BaseModel

from .user_read import UserRead


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserRead
