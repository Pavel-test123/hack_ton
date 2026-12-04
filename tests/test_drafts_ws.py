from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from docflow_agent.api.drafts import router as drafts_router
from docflow_agent.core.config import Settings
from docflow_agent.domain.use_cases.generate_draft import GenerateDraftUseCase
from docflow_agent.domain.use_cases.revise_draft import ReviseDraftUseCase


def make_draft() -> SimpleNamespace:
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        document_type="government_resolution",
        status="ready",
        version=1,
        title="Тестовый проект",
        issuer="Правительство Калининградской области",
        payload={
            "schema_version": "0.1.0",
            "stage": "draft",
            "document_type": "government_resolution",
            "draft_year": 2026,
            "issuer": "Правительство Калининградской области",
            "place": "Калининград",
            "title": "Тестовый проект",
        },
        pdf_path=None,
        created_at=now,
        updated_at=now,
    )


class FakeGenerate:
    async def execute(self, request, *, answers=None, progress=None):
        if progress is not None:
            await progress("llm", 50, "Генерирую JSON")
        return make_draft()


class FakeRevise:
    async def execute(self, draft_id, *, instruction, answers=None, progress=None):
        if progress is not None:
            await progress("llm", 50, "Дорабатываю JSON")
        return make_draft()

    async def answer(self, draft_id, *, answers, progress=None):
        if progress is not None:
            await progress("llm", 50, "Применяю ответы")
        return make_draft()


class FakeContainer:
    def __init__(self) -> None:
        self.settings = Settings(api_token="dev-token")

    async def get(self, type_: type) -> Any:
        if type_ is Settings:
            return self.settings
        if type_ is GenerateDraftUseCase:
            return FakeGenerate()
        if type_ is ReviseDraftUseCase:
            return FakeRevise()
        raise LookupError(type_)


def make_app() -> FastAPI:
    app = FastAPI()
    app.state.container = FakeContainer()
    app.include_router(drafts_router)
    return app


def test_drafts_websocket_generate() -> None:
    app = make_app()
    with TestClient(app) as client:
        with client.websocket_connect("/api/v1/drafts/ws?token=dev-token") as ws:
            ws.send_json(
                {
                    "action": "generate",
                    "payload": {
                        "document_type": "government_resolution",
                        "preamble": "В целях поддержки получателей субсидий.",
                        "body": "1. Утвердить порядок предоставления субсидий.",
                        "conclusion": (
                            "Настоящее постановление вступает в силу "
                            "со дня опубликования."
                        ),
                    },
                }
            )
            started = ws.receive_json()
            progress = ws.receive_json()
            done = ws.receive_json()

    assert started["type"] == "generation_started"
    assert progress["type"] == "generation_progress"
    assert progress["stage"] == "llm"
    assert progress["percent"] == 50
    assert done["type"] == "generation_done"
    assert done["draft"]["document_type"] == "government_resolution"
    assert done["draft"]["pdf_url"].endswith("/pdf")
    assert done["draft"]["docx_url"].endswith("/docx")


def test_drafts_websocket_revise() -> None:
    app = make_app()
    with TestClient(app) as client:
        with client.websocket_connect("/api/v1/drafts/ws?token=dev-token") as ws:
            ws.send_json(
                {
                    "action": "revise",
                    "draft_id": str(uuid4()),
                    "instruction": "Добавить пункт о контроле.",
                }
            )
            started = ws.receive_json()
            progress = ws.receive_json()
            done = ws.receive_json()

    assert started["mode"] == "revise"
    assert progress["type"] == "generation_progress"
    assert done["type"] == "generation_done"


def test_drafts_websocket_rejects_bad_token() -> None:
    app = make_app()
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/api/v1/drafts/ws?token=bad") as ws:
                ws.receive_json()
