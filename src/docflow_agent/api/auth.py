"""Регистрация, вход и текущий пользователь."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from ..api.depends import (
    get_current_identity,
    get_login_user_use_case,
    get_register_user_use_case,
)
from ..domain.use_cases.login_user import LoginUserUseCase
from ..domain.use_cases.register_user import RegisterUserUseCase
from ..schemas.auth.auth_identity import AuthIdentity
from ..schemas.auth.auth_response import AuthResponse
from ..schemas.auth.login_request import LoginRequest
from ..schemas.auth.register_request import RegisterRequest

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    request: RegisterRequest,
    use_case: Annotated[RegisterUserUseCase, Depends(get_register_user_use_case)],
) -> AuthResponse:
    return await use_case.execute(request)


@router.post("/login", response_model=AuthResponse)
async def login(
    request: LoginRequest,
    use_case: Annotated[LoginUserUseCase, Depends(get_login_user_use_case)],
) -> AuthResponse:
    return await use_case.execute(request)


@router.get("/me", response_model=AuthIdentity)
async def me(
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
) -> AuthIdentity:
    return identity
