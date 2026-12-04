"""Вход и текущий пользователь. Самостоятельной регистрации нет."""

from typing import Annotated

from fastapi import APIRouter, Depends

from ..api.depends import get_current_identity, get_login_user_use_case
from ..domain.use_cases.login_user import LoginUserUseCase
from ..schemas.auth.auth_identity import AuthIdentity
from ..schemas.auth.auth_response import AuthResponse
from ..schemas.auth.login_request import LoginRequest

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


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
