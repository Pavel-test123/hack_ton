from datetime import UTC, datetime
from uuid import uuid4

from docflow_agent.core.config import Settings
from docflow_agent.core.token_service import TokenService
from docflow_agent.schemas.auth.auth_identity import AuthIdentity


def test_password_hash_roundtrip() -> None:
    service = TokenService(Settings(auth_secret="secret"))
    stored = service.hash_password("correct horse battery staple")

    assert stored.startswith("pbkdf2_sha256$")
    assert service.verify_password("correct horse battery staple", stored)
    assert not service.verify_password("wrong", stored)


def test_user_token_roundtrip() -> None:
    service = TokenService(Settings(auth_secret="secret", auth_token_ttl_hours=1))
    user_id = uuid4()
    identity = AuthIdentity(
        user_id=user_id,
        username="ivan",
        display_name="Иван",
        role="admin",
    )

    token, expires_at = service.create_token(identity)
    resolved = service.resolve(token)

    assert isinstance(expires_at, datetime)
    assert expires_at > datetime.now(UTC)
    assert resolved == identity


def test_api_token_and_local_mode() -> None:
    with_api = TokenService(Settings(api_token="api-secret"))
    without_api = TokenService(Settings(api_token=None))

    assert with_api.resolve("api-secret").username == "api-user"
    assert with_api.resolve("bad") is None
    assert with_api.resolve(None) is None
    assert without_api.resolve(None).username == "local-user"


def test_tampered_token_is_rejected() -> None:
    service = TokenService(Settings(auth_secret="secret"))
    token, _ = service.create_token(AuthIdentity(username="ivan"))

    assert service.resolve(token + "x") is None
