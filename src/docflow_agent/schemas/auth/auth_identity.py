"""Идентичность пользователя, полученная из токена."""

from uuid import UUID

from pydantic import BaseModel


class AuthIdentity(BaseModel):
    """Кто выполняет запрос: пользователь или служебный API-токен."""

    user_id: UUID | None = None
    username: str
    display_name: str | None = None
    role: str = "user"
