from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from docflow_agent.core.exceptions.draft_not_found import DraftNotFound
from docflow_agent.domain.use_cases import generate_press_release as use_case_module
from docflow_agent.domain.use_cases.generate_press_release import (
    GeneratePressReleaseUseCase,
)
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_type import DraftType
from docflow_agent.schemas.drafts.press_release import PressRelease
from docflow_agent.schemas.drafts.press_release_tone import PressReleaseTone


def _draft_payload() -> dict:
    payload = DraftTemplateCatalog().get_template(DraftType.GOVERNMENT_RESOLUTION)
    payload.update(
        {
            "title": "О мерах поддержки семей",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить порядок предоставления поддержки.",
                }
            ],
        }
    )
    return payload


def _draft(version: int = 3) -> SimpleNamespace:
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        version=version,
        payload=_draft_payload(),
        created_at=now,
        updated_at=now,
    )


def _release() -> PressRelease:
    return PressRelease(
        tone=PressReleaseTone.SOCIAL,
        headline="Новые меры поддержки семей",
        lead="Правительство области утвердило порядок поддержки.",
        body=["Меры касаются семей с детьми."],
        key_facts=["Утверждён порядок поддержки"],
    )


class FakeDraftRepository:
    next_draft: SimpleNamespace | None = None

    def __init__(self, session) -> None:
        self._session = session

    async def get(self, draft_id):
        return type(self).next_draft


class FakePressReleaseRepository:
    saved: dict | None = None

    def __init__(self, session) -> None:
        self._session = session

    async def upsert(self, **kwargs):
        type(self).saved = kwargs
        now = datetime.now(UTC)
        return SimpleNamespace(
            id=uuid4(),
            draft_id=kwargs["draft_id"],
            tone=kwargs["tone"],
            payload=kwargs["payload"],
            source_draft_version=kwargs["source_draft_version"],
            created_at=now,
            updated_at=now,
        )


class FakeGenerator:
    def __init__(self, release: PressRelease) -> None:
        self._release = release
        self.calls: list[dict] = []

    async def generate(self, *, document, tone, instruction=None):
        self.calls.append(
            {
                "document": document,
                "tone": tone,
                "instruction": instruction,
            }
        )
        return self._release


class FakeSession:
    async def __aenter__(self):
        return object()

    async def __aexit__(self, *args):
        return False


class FakeDatabase:
    def session(self):
        return FakeSession()


async def test_use_case_saves_release_with_source_version(monkeypatch) -> None:
    draft = _draft(version=3)
    FakeDraftRepository.next_draft = draft
    FakePressReleaseRepository.saved = None
    monkeypatch.setattr(
        use_case_module,
        "DraftRepository",
        FakeDraftRepository,
    )
    monkeypatch.setattr(
        use_case_module,
        "PressReleaseRepository",
        FakePressReleaseRepository,
    )
    generator = FakeGenerator(_release())
    use_case = GeneratePressReleaseUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        generator,  # type: ignore[arg-type]
    )

    saved, draft_version = await use_case.execute(
        draft.id,
        tone=PressReleaseTone.SOCIAL,
        instruction="Коротко для соцсетей.",
    )

    assert draft_version == 3
    assert saved.source_draft_version == 3
    assert FakePressReleaseRepository.saved is not None
    assert FakePressReleaseRepository.saved["tone"] == "social"
    assert (
        FakePressReleaseRepository.saved["payload"]["headline"]
        == "Новые меры поддержки семей"
    )
    assert generator.calls[0]["tone"] is PressReleaseTone.SOCIAL
    assert generator.calls[0]["instruction"] == "Коротко для соцсетей."
    assert generator.calls[0]["document"].title == "О мерах поддержки семей"


async def test_use_case_raises_when_draft_missing(monkeypatch) -> None:
    FakeDraftRepository.next_draft = None
    monkeypatch.setattr(
        use_case_module,
        "DraftRepository",
        FakeDraftRepository,
    )
    use_case = GeneratePressReleaseUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        FakeGenerator(_release()),  # type: ignore[arg-type]
    )

    with pytest.raises(DraftNotFound):
        await use_case.execute(uuid4(), tone=PressReleaseTone.OFFICIAL)
