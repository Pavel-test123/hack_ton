"""Зависимости FastAPI."""

from collections.abc import AsyncIterator
from typing import Annotated

from dishka import AsyncContainer
from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import Settings
from ..core.exceptions.unauthorized import Unauthorized
from ..core.scheduler import PeriodicSyncScheduler
from ..core.token_service import TokenService
from ..domain.use_cases.analyze_document import AnalyzeDocumentUseCase
from ..domain.use_cases.extract_draft_example import ExtractDraftExampleUseCase
from ..domain.use_cases.generate_draft import GenerateDraftUseCase
from ..domain.use_cases.generate_press_release import GeneratePressReleaseUseCase
from ..domain.use_cases.improve_draft_prompt import ImproveDraftPromptUseCase
from ..domain.use_cases.login_user import LoginUserUseCase
from ..domain.use_cases.register_user import RegisterUserUseCase
from ..domain.use_cases.review_document import ReviewDocumentUseCase
from ..domain.use_cases.revise_draft import ReviseDraftUseCase
from ..infrastructure.drafts.template_catalog import DraftTemplateCatalog
from ..infrastructure.postgres.database import Database
from ..infrastructure.postgres.repositories.document_repository import DocumentRepository
from ..infrastructure.postgres.repositories.draft_repository import DraftRepository
from ..infrastructure.postgres.repositories.press_release_repository import (
    PressReleaseRepository,
)
from ..infrastructure.review.review_store import ReviewStore
from ..schemas.auth.auth_identity import AuthIdentity


def get_container(request: Request) -> AsyncContainer:
    container = getattr(request.app.state, "container", None)
    if container is None:
        raise RuntimeError("DI-контейнер не инициализирован")
    return container


async def get_settings_dep(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> Settings:
    return await container.get(Settings)


async def get_token_service(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> TokenService:
    return await container.get(TokenService)


async def get_current_identity(
    token_service: Annotated[TokenService, Depends(get_token_service)],
    x_api_token: Annotated[str | None, Header(alias="X-API-Token")] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> AuthIdentity:
    """Единственная точка идентификации пользователя."""
    token = x_api_token
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()

    identity = token_service.resolve(token)
    if identity is None:
        raise Unauthorized()
    return identity


async def get_current_user(
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
) -> str:
    return identity.username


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


async def get_press_release_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PressReleaseRepository:
    return PressReleaseRepository(session)


async def get_draft_catalog(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> DraftTemplateCatalog:
    return await container.get(DraftTemplateCatalog)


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


async def get_improve_draft_prompt_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> ImproveDraftPromptUseCase:
    return await container.get(ImproveDraftPromptUseCase)


async def get_scheduler(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> PeriodicSyncScheduler:
    return await container.get(PeriodicSyncScheduler)


async def get_analysis_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> AnalyzeDocumentUseCase:
    return await container.get(AnalyzeDocumentUseCase)


async def get_review_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> ReviewDocumentUseCase:
    return await container.get(ReviewDocumentUseCase)


async def get_review_store(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> ReviewStore:
    return await container.get(ReviewStore)


async def get_register_user_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> RegisterUserUseCase:
    return await container.get(RegisterUserUseCase)


async def get_login_user_use_case(
    container: Annotated[AsyncContainer, Depends(get_container)],
) -> LoginUserUseCase:
    return await container.get(LoginUserUseCase)
