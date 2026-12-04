from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from docflow_agent.api.drafts import router as drafts_router
from docflow_agent.core.config import Settings
from docflow_agent.core.exceptions.unauthorized import Unauthorized
from docflow_agent.core.token_service import TokenService
from docflow_agent.domain.use_cases.generate_press_release import (
    GeneratePressReleaseUseCase,
)


def _release(draft_id) -> SimpleNamespace:
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        draft_id=draft_id,
        tone="social",
        payload={
            "tone": "social",
            "headline": "Новые меры поддержки семей",
            "lead": "Правительство области утвердило порядок поддержки.",
            "body": ["Меры касаются семей с детьми."],
            "key_facts": ["Утверждён порядок поддержки"],
            "quote": None,
            "contacts": None,
            "hashtags": ["#поддержка"],
            "missing_info": [],
        },
        source_draft_version=1,
        created_at=now,
        updated_at=now,
    )


class FakeUseCase:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def execute(self, draft_id, *, tone, instruction=None):
        self.calls.append(
            {"draft_id": draft_id, "tone": tone, "instruction": instruction}
        )
        return _release(draft_id), 2


class FakeContainer:
    def __init__(self) -> None:
        self.settings = Settings(api_token="dev-token")
        self.use_case = FakeUseCase()

    async def get(self, type_: type) -> Any:
        if type_ is Settings:
            return self.settings
        if type_ is TokenService:
            return TokenService(self.settings)
        if type_ is GeneratePressReleaseUseCase:
            return self.use_case
        raise LookupError(type_)


def make_app() -> tuple[FastAPI, FakeContainer]:
    app = FastAPI()
    container = FakeContainer()
    app.state.container = container
    app.include_router(drafts_router)
    return app, container


def test_generate_press_release_endpoint() -> None:
    app, container = make_app()
    draft_id = uuid4()

    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/drafts/{draft_id}/press-releases",
            headers={"X-API-Token": "dev-token"},
            json={"tone": "social", "instruction": "Коротко для соцсетей."},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["tone"] == "social"
    assert body["source_draft_version"] == 1
    assert body["is_stale"] is True
    assert body["payload"]["hashtags"] == ["#поддержка"]
    assert container.use_case.calls[0]["tone"] == "social"
    assert container.use_case.calls[0]["instruction"] == "Коротко для соцсетей."


def test_generate_press_release_requires_token() -> None:
    app, _container = make_app()

    with pytest.raises(Unauthorized):
        with TestClient(app) as client:
            client.post(
                f"/api/v1/drafts/{uuid4()}/press-releases",
                json={"tone": "official"},
            )
