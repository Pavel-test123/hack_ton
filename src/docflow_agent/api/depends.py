"""Зависимости FastAPI."""

from collections.abc import AsyncIterator
from typing import Annotated

from dishka import AsyncContainer
from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import Settings
from ..core.exceptions.unauthorized import Unauthorized
from ..core.scheduler import PeriodicSyncScheduler
from ..domain.drafts.draft_readiness_checker import DraftReadinessChecker
from ..domain.use_cases.analyze_document import AnalyzeDocumentUseCase
from ..domain.use_cases.ask_documents import AskDocumentUseCase
from ..domain.use_cases.extract_draft_example import ExtractDraftExampleUseCase
from ..domain.use_cases.generate_draft import GenerateDraftUseCase
from ..domain.use_cases.generate_press_release import GeneratePressReleaseUseCase
from ..domain.use_cases.ingest_basis_document import IngestBasisDocumentUseCase
from ..domain.use_cases.review_document import ReviewDocumentUseCase
from ..domain.use_cases.revise_draft import ReviseDraftUseCase
from ..infrastructure.drafts.docx_renderer import DraftDocxRenderer
from ..infrastructure.drafts.pdf_renderer import DraftPdfRenderer
from ..infrastructure.drafts.subtype_catalog import DraftSubtypeCatalog
from ..infrastructure.drafts.template_catalog import DraftTemplateCatalog
from ..infrastructure.postgres.database import Database
from ..infrastructure.postgres.repositories.document_note_repository import (
    DocumentNoteRepository,
)
from ..infrastructure.postgres.repositories.document_repository import DocumentRepository
from ..infrastructure.postgres.repositories.draft_repository import DraftRepository
from ..infrastructure.postgres.repositories.press_release_repository import (
    PressReleaseRepository,
)
from ..infrastructure.review.review_file_store import ReviewFileStore
from ..infrastructure.review.review_store import ReviewStore


def get_container(request: Request) -> AsyncContainer:
    container = getattr(request.app.state, "container", None)
    if container is None:
        raise RuntimeError("DI-контейнер не инициализирован")
    return container


async def get_settings_dep(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> Settings:
    return await container.get(Settings)


def is_token_valid(settings: Settings, token: str | None) -> bool:
    if not settings.api_token:
        return True
    return token == settings.api_token


async def get_current_user(
    settings: Annotated[Settings, Depends(get_settings_dep)],
    x_api_token: Annotated[str | None, Header(alias="X-API-Token")] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    """Единственная точка идентификации пользователя."""
    if not settings.api_token:
        return "local-user"

    token = x_api_token
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()

    if not is_token_valid(settings, token):
        raise Unauthorized()
    return "api-user"


async def get_session(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> AsyncIterator[AsyncSession]:
    database: Database = await container.get(Database)
    async with database.session() as session:
        yield session


async def get_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DocumentRepository:
    return DocumentRepository(session)


async def get_draft_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DraftRepository:
    return DraftRepository(session)


async def get_document_note_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DocumentNoteRepository:
    return DocumentNoteRepository(session)


async def get_press_release_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PressReleaseRepository:
    return PressReleaseRepository(session)


async def get_draft_catalog(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> DraftTemplateCatalog:
    return await container.get(DraftTemplateCatalog)


async def get_draft_subtype_catalog(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> DraftSubtypeCatalog:
    return await container.get(DraftSubtypeCatalog)


async def get_draft_pdf_renderer(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> DraftPdfRenderer:
    return await container.get(DraftPdfRenderer)


async def get_draft_docx_renderer(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> DraftDocxRenderer:
    return await container.get(DraftDocxRenderer)


async def get_draft_readiness_checker(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> DraftReadinessChecker:
    return await container.get(DraftReadinessChecker)


async def get_generate_draft_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> GenerateDraftUseCase:
    return await container.get(GenerateDraftUseCase)


async def get_revise_draft_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> ReviseDraftUseCase:
    return await container.get(ReviseDraftUseCase)


async def get_generate_press_release_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> GeneratePressReleaseUseCase:
    return await container.get(GeneratePressReleaseUseCase)


async def get_extract_draft_example_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> ExtractDraftExampleUseCase:
    return await container.get(ExtractDraftExampleUseCase)


async def get_ingest_basis_document_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> IngestBasisDocumentUseCase:
    return await container.get(IngestBasisDocumentUseCase)


async def get_scheduler(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> PeriodicSyncScheduler:
    return await container.get(PeriodicSyncScheduler)


async def get_analysis_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> AnalyzeDocumentUseCase:
    return await container.get(AnalyzeDocumentUseCase)


async def get_ask_document_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> AskDocumentUseCase:
    return await container.get(AskDocumentUseCase)


async def get_review_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> ReviewDocumentUseCase:
    return await container.get(ReviewDocumentUseCase)


async def get_review_store(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> ReviewStore:
    return await container.get(ReviewStore)


def get_review_file_store(
    settings: Annotated[Settings, Depends(get_settings_dep)],
) -> ReviewFileStore:
    return ReviewFileStore(settings.review_storage_dir)
