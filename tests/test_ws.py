from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from docflow_agent.api import ws as ws_module
from docflow_agent.api.ws import _is_authorized
from docflow_agent.api.ws import router as ws_router
from docflow_agent.core.config import Settings
from docflow_agent.infrastructure.postgres.database import Database


class FakeSession:
    async def __aenter__(self) -> "FakeSession":
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None


class FakeRepository:
    def __init__(self, session: Any) -> None:
        self._session = session

    async def count(self) -> int:
        return 23

    async def importance_counts(self) -> dict[str, int]:
        return {"critical": 1, "important": 11, "informational": 11}


class FakeDatabase:
    def session(self) -> FakeSession:
        return FakeSession()


class FakeContainer:
    def __init__(self) -> None:
        self.settings = Settings(api_token="dev-token", app_name="test-app")

    async def get(self, type_: type) -> Any:
        if type_ is Settings:
            return self.settings
        if type_ is Database:
            return FakeDatabase()
        raise LookupError(type_)


def make_app() -> FastAPI:
    app = FastAPI()
    app.state.container = FakeContainer()
    app.include_router(ws_router)
    return app


def test_is_authorized() -> None:
    settings = Settings(api_token="secret")
    assert _is_authorized(settings, "secret")
    assert not _is_authorized(settings, "bad")
    assert _is_authorized(Settings(api_token=None), None)


def test_websocket_connected_stats_and_ping(monkeypatch) -> None:
    monkeypatch.setattr(ws_module, "DocumentRepository", FakeRepository)
    app = make_app()

    with TestClient(app) as client:
        with client.websocket_connect("/api/v1/ws?token=dev-token") as websocket:
            connected = websocket.receive_json()
            stats = websocket.receive_json()
            websocket.send_json({"action": "ping"})
            pong = websocket.receive_json()

    assert connected["type"] == "connected"
    assert connected["app"] == "test-app"
    assert stats["type"] == "stats"
    assert stats["total"] == 23
    assert stats["importance"]["critical"] == 1
    assert pong == {"type": "pong"}


def test_websocket_rejects_bad_token(monkeypatch) -> None:
    monkeypatch.setattr(ws_module, "DocumentRepository", FakeRepository)
    app = make_app()

    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/api/v1/ws?token=bad") as websocket:
                websocket.receive_json()
