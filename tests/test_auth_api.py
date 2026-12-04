from datetime import UTC, datetime
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from docflow_agent.api.auth import router as auth_router
from docflow_agent.api.depends import (
    get_current_identity,
    get_login_user_use_case,
)
from docflow_agent.schemas.auth.auth_identity import AuthIdentity
from docflow_agent.schemas.auth.auth_response import AuthResponse
from docflow_agent.schemas.auth.user_read import UserRead


def make_response() -> AuthResponse:
    user = UserRead(
        id=uuid4(),
        username="tester",
        display_name="Тестовый",
        role="admin",
        created_at=datetime.now(UTC),
    )
    return AuthResponse(
        access_token="token-value",
        expires_at=datetime.now(UTC),
        user=user,
    )


class FakeLogin:
    async def execute(self, request) -> AuthResponse:
        assert request.password == "password123"
        return make_response()


def make_client() -> TestClient:
    app = FastAPI()
    app.include_router(auth_router)
    app.dependency_overrides[get_login_user_use_case] = lambda: FakeLogin()
    app.dependency_overrides[get_current_identity] = lambda: AuthIdentity(
        username="tester",
        role="admin",
    )
    return TestClient(app)


def test_login_and_me() -> None:
    client = make_client()

    logged_in = client.post(
        "/api/v1/auth/login",
        json={"username": "tester", "password": "password123"},
    )
    me = client.get("/api/v1/auth/me")

    assert logged_in.status_code == 200
    assert logged_in.json()["access_token"] == "token-value"
    assert me.status_code == 200
    assert me.json()["username"] == "tester"
    assert me.json()["role"] == "admin"


def test_registration_endpoint_is_absent() -> None:
    client = make_client()

    response = client.post(
        "/api/v1/auth/register",
        json={"username": "new", "password": "password123"},
    )

    assert response.status_code == 404
