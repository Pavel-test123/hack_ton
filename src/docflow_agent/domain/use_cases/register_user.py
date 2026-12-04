"""Регистрация пользователя и выдача токена."""

import asyncio

from ...core.config import Settings
from ...core.exceptions.registration_disabled import RegistrationDisabled
from ...core.exceptions.user_already_exists import UserAlreadyExists
from ...core.token_service import TokenService
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.repositories.user_repository import UserRepository
from ...schemas.auth.auth_identity import AuthIdentity
from ...schemas.auth.auth_response import AuthResponse
from ...schemas.auth.register_request import RegisterRequest
from ...schemas.auth.user_read import UserRead


class RegisterUserUseCase:
    """Создаёт пользователя; первый зарегистрированный становится админом."""

    def __init__(
        self,
        database: Database,
        settings: Settings,
        token_service: TokenService,
    ) -> None:
        self._database = database
        self._settings = settings
        self._tokens = token_service

    async def execute(self, request: RegisterRequest) -> AuthResponse:
        if not self._settings.auth_registration_enabled:
            raise RegistrationDisabled()

        async with self._database.session() as session:
            repository = UserRepository(session)
            if await repository.get_by_username(request.username) is not None:
                raise UserAlreadyExists()
            role = "admin" if await repository.count() == 0 else "user"
            password_hash = await asyncio.to_thread(
                self._tokens.hash_password,
                request.password,
            )
            user = await repository.create(
                username=request.username,
                password_hash=password_hash,
                display_name=request.display_name,
                role=role,
            )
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
