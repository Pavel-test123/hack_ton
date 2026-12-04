from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from docflow_agent.core.config import Settings
from docflow_agent.core.exceptions.draft_input_error import DraftInputError
from docflow_agent.domain.drafts.draft_validator import DraftValidator
from docflow_agent.domain.use_cases import generate_draft as generate_module
from docflow_agent.domain.use_cases.generate_draft import GenerateDraftUseCase
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_create_request import DraftCreateRequest
from docflow_agent.schemas.drafts.draft_document import DraftDocument
from docflow_agent.schemas.drafts.draft_type import DraftType


class FakeRepo:
    created: dict | None = None

    def __init__(self, session) -> None:
        self._session = session

    async def create(self, **kwargs):
        type(self).created = kwargs
        now = datetime.now(UTC)
        return SimpleNamespace(
            id=kwargs["draft_id"],
            document_type=kwargs["document_type"],
            status=kwargs["status"],
            version=1,
            title=kwargs["title"],
            issuer=kwargs["issuer"],
            payload=kwargs["payload"],
            pdf_path=kwargs["pdf_path"],
            created_at=now,
            updated_at=now,
        )


class FakeSession:
    async def __aenter__(self):
        return object()

    async def __aexit__(self, *args):
        return False


class FakeDatabase:
    def session(self):
        return FakeSession()


class FakeGenerator:
    def __init__(self, catalog: DraftTemplateCatalog) -> None:
        self._catalog = catalog

    async def generate(
        self,
        request,
        *,
        answers=None,
        legal_context=None,
        subtype_template=None,
    ):
        template = self._catalog.get_template(request.document_type)
        template.update(
            {
                "title": "О порядке предоставления субсидий",
                "clauses": [
                    {
                        "id": "clause-1",
                        "number": 1,
                        "text": "Утвердить порядок предоставления субсидий.",
                    }
                ],
                "legal_bases": [{"title": "Бюджетный кодекс Российской Федерации"}],
                "signature_block": {
                    "position": "Губернатор Калининградской области",
                    "name": "И.И. Иванов",
                },
                "executor": {
                    "full_name": "Петров Пётр Петрович",
                    "phone": "+7 4012",
                },
            }
        )
        return DraftDocument.model_validate(template)


class FakeRenderer:
    def render(
        self,
        document: DraftDocument,
        output_path: Path,
        *,
        requires_revision: bool = False,
    ) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"%PDF-1.4 test")


class FakeEmptyGenerator:
    def __init__(self, catalog: DraftTemplateCatalog) -> None:
        self._catalog = catalog

    async def generate(
        self,
        request,
        *,
        answers=None,
        legal_context=None,
        subtype_template=None,
    ):
        template = self._catalog.get_template(request.document_type)
        template.update(
            {
                "title": "Сватики Все",
                "clauses": [],
                "legal_bases": [{"title": "Придумай Сам"}],
            }
        )
        return DraftDocument.model_validate(template)


async def test_generate_use_case_stores_pdf_path(monkeypatch, tmp_path: Path) -> None:
    FakeRepo.created = None
    monkeypatch.setattr(generate_module, "DraftRepository", FakeRepo)
    catalog = DraftTemplateCatalog()
    settings = Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        draft_storage_dir=tmp_path,
        llm_enabled=True,
        llm_api_key="test-key",
    )
    use_case = GenerateDraftUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        settings,
        catalog,
        FakeGenerator(catalog),  # type: ignore[arg-type]
        DraftValidator(),
        FakeRenderer(),  # type: ignore[arg-type]
    )
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble="В целях поддержки получателей субсидий.",
        body="1. Утвердить порядок предоставления субсидий.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
    )

    draft = await use_case.execute(request)

    assert FakeRepo.created is not None
    assert FakeRepo.created["pdf_path"] == str(tmp_path / f"{draft.id}.pdf")
    assert Path(FakeRepo.created["pdf_path"]).exists()
    assert FakeRepo.created["payload"]["stage"] == "draft"


async def test_generate_use_case_completes_empty_draft(
    monkeypatch,
    tmp_path: Path,
) -> None:
    FakeRepo.created = None
    monkeypatch.setattr(generate_module, "DraftRepository", FakeRepo)
    catalog = DraftTemplateCatalog()
    settings = Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        draft_storage_dir=tmp_path,
        llm_enabled=True,
        llm_api_key="test-key",
    )
    use_case = GenerateDraftUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        settings,
        catalog,
        FakeEmptyGenerator(catalog),  # type: ignore[arg-type]
        DraftValidator(),
        FakeRenderer(),  # type: ignore[arg-type]
    )
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble="В целях поддержки граждан.",
        body="1. Утвердить порядок предоставления мер поддержки.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
    )

    draft = await use_case.execute(request)

    assert FakeRepo.created is not None
    assert FakeRepo.created["pdf_path"] == str(tmp_path / f"{draft.id}.pdf")
    assert Path(FakeRepo.created["pdf_path"]).exists()
    assert FakeRepo.created["status"] == "needs_input"
    assert FakeRepo.created["payload"]["title"].startswith("О ")
    assert FakeRepo.created["payload"]["legal_bases"] == []
    assert len(FakeRepo.created["payload"]["clauses"]) >= 3
    codes = {
        flag["code"] for flag in FakeRepo.created["payload"]["review_flags"]
    }
    assert "NEUTRAL_BOILERPLATE_USED" in codes
    assert "DRAFT_REQUIRES_REVISION" not in codes


async def test_generate_use_case_rejects_abusive_body(
    monkeypatch,
    tmp_path: Path,
) -> None:
    FakeRepo.created = None
    monkeypatch.setattr(generate_module, "DraftRepository", FakeRepo)
    catalog = DraftTemplateCatalog()
    settings = Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        draft_storage_dir=tmp_path,
        llm_enabled=True,
        llm_api_key="test-key",
    )
    use_case = GenerateDraftUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        settings,
        catalog,
        FakeGenerator(catalog),  # type: ignore[arg-type]
        DraftValidator(),
        FakeRenderer(),  # type: ignore[arg-type]
    )
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble="В целях обеспечения безопасности граждан",
        body="1. сажать на бутылку и пиздить",
        conclusion="Контроль возложить на заместителя Председателя.",
    )

    with pytest.raises(DraftInputError):
        await use_case.execute(request)

    assert FakeRepo.created is None


async def test_generate_use_case_rejects_unknown_subtype(
    monkeypatch,
    tmp_path: Path,
) -> None:
    FakeRepo.created = None
    monkeypatch.setattr(generate_module, "DraftRepository", FakeRepo)
    catalog = DraftTemplateCatalog()
    settings = Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        draft_storage_dir=tmp_path,
        llm_enabled=True,
        llm_api_key="test-key",
    )
    use_case = GenerateDraftUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        settings,
        catalog,
        FakeGenerator(catalog),  # type: ignore[arg-type]
        DraftValidator(),
        FakeRenderer(),  # type: ignore[arg-type]
    )
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        subtype="quarantine",
        preamble="В целях поддержки получателей субсидий.",
        body="1. Утвердить порядок предоставления субсидий.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
    )

    with pytest.raises(DraftInputError):
        await use_case.execute(request)

    assert FakeRepo.created is None


async def test_generate_use_case_passes_subtype_template_to_generator(
    monkeypatch,
    tmp_path: Path,
) -> None:
    FakeRepo.created = None
    monkeypatch.setattr(generate_module, "DraftRepository", FakeRepo)
    catalog = DraftTemplateCatalog()

    class SubtypeGenerator(FakeGenerator):
        used_subtype = None

        async def generate(
            self,
            request,
            *,
            answers=None,
            legal_context=None,
            subtype_template=None,
        ):
            type(self).used_subtype = subtype_template
            return await super().generate(
                request,
                answers=answers,
                legal_context=legal_context,
                subtype_template=subtype_template,
            )

    settings = Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        draft_storage_dir=tmp_path,
        llm_enabled=True,
        llm_api_key="test-key",
    )
    use_case = GenerateDraftUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        settings,
        catalog,
        SubtypeGenerator(catalog),  # type: ignore[arg-type]
        DraftValidator(),
        FakeRenderer(),  # type: ignore[arg-type]
    )
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        subtype="subsidy",
        preamble="В целях поддержки получателей субсидий.",
        body="1. Утвердить порядок предоставления субсидий.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
    )
    stages: list[str] = []

    async def progress(stage: str, percent: int, message: str) -> None:
        stages.append(stage)

    await use_case.execute(request, progress=progress)

    assert "subtype" in stages
    assert SubtypeGenerator.used_subtype is not None
    assert SubtypeGenerator.used_subtype.id == "subsidy"


