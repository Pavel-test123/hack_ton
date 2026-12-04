"""Вход пользователя по логину и паролю."""

import asyncio

from ...core.exceptions.invalid_credentials import InvalidCredentials
from ...core.token_service import TokenService
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.repositories.user_repository import UserRepository
from ...schemas.auth.auth_identity import AuthIdentity
from ...schemas.auth.auth_response import AuthResponse
from ...schemas.auth.login_request import LoginRequest
from ...schemas.auth.user_read import UserRead


class LoginUserUseCase:
    """Проверяет пароль и выпускает токен доступа."""

    def __init__(
        self,
        database: Database,
        token_service: TokenService,
    ) -> None:
        self._database = database
        self._tokens = token_service

    async def execute(self, request: LoginRequest) -> AuthResponse:
        async with self._database.session() as session:
            user = await UserRepository(session).get_by_username(request.username)
        if user is None:
            raise InvalidCredentials()
        valid = await asyncio.to_thread(
            self._tokens.verify_password,
            request.password,
            user.password_hash,
        )
        if not valid:
            raise InvalidCredentials()

        identity = AuthIdentity(
            user_id=user.id,
            username=user.username,
            display_name=user.display_name,
            role=user.role,
        )
        token, expires_at = self._tokens.create_token(identity)
        return AuthResponse(
            access_token=token,
            expires_at=expires_at,
            user=UserRead.model_validate(user),
        )
