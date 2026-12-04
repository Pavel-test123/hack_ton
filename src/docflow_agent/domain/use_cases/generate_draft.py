"""Сценарий создания проекта акта."""

import asyncio
from uuid import uuid4

from ...core.config import Settings
from ...core.exceptions.draft_input_error import DraftInputError
from ...infrastructure.drafts.draft_generator import DraftGenerator
from ...infrastructure.drafts.pdf_renderer import DraftPdfRenderer
from ...infrastructure.drafts.subtype_catalog import DraftSubtypeCatalog
from ...infrastructure.drafts.template_catalog import DraftTemplateCatalog
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.models.draft import Draft
from ...infrastructure.postgres.repositories.draft_repository import DraftRepository
from ...schemas.drafts.draft_create_request import DraftCreateRequest
from ...schemas.drafts.draft_subtype_template import DraftSubtypeTemplate
from ..drafts.content_safety_checker import ContentSafetyChecker
from ..drafts.draft_completer import DraftCompleter
from ..drafts.draft_readiness_checker import DraftReadinessChecker
from ..drafts.draft_validator import DraftValidator
from ..drafts.legal_basis_search import LegalBasisSearch
from ..drafts.legal_basis_validator import LegalBasisValidator
from ..drafts.legal_context_resolver import LegalContextResolver
from ..drafts.request_sanitizer import DraftRequestSanitizer
from .progress import ProgressCallback, emit_progress


class GenerateDraftUseCase:
    """Генерирует JSON, проверяет его и сразу собирает PDF."""

    def __init__(
        self,
        database: Database,
        settings: Settings,
        catalog: DraftTemplateCatalog,
        generator: DraftGenerator,
        validator: DraftValidator,
        renderer: DraftPdfRenderer,
        legal_resolver: LegalContextResolver | None = None,
        legal_validator: LegalBasisValidator | None = None,
        legal_search: LegalBasisSearch | None = None,
        readiness: DraftReadinessChecker | None = None,
        sanitizer: DraftRequestSanitizer | None = None,
        completer: DraftCompleter | None = None,
        content_safety: ContentSafetyChecker | None = None,
        subtypes: DraftSubtypeCatalog | None = None,
    ) -> None:
        self._database = database
        self._settings = settings
        self._catalog = catalog
        self._generator = generator
        self._validator = validator
        self._renderer = renderer
        self._subtypes = subtypes or DraftSubtypeCatalog()
        self._legal_resolver = legal_resolver
        self._legal_validator = legal_validator
        self._legal_search = legal_search
        self._readiness = readiness or DraftReadinessChecker()
        self._sanitizer = sanitizer or DraftRequestSanitizer()
        self._completer = completer or DraftCompleter()
        self._content_safety = content_safety or ContentSafetyChecker()

    async def execute(
        self,
        request: DraftCreateRequest,
        *,
        answers: dict[str, str] | None = None,
        progress: ProgressCallback | None = None,
    ) -> Draft:
        await emit_progress(progress, "validate_request", 5, "Проверка запроса")
        issues = self._content_safety.check_request(request)
        if issues:
            raise DraftInputError(
                "Формулировка содержит недопустимые выражения ("
                + "; ".join(issues)
                + "). Опишите меру регулирования официально: «установить "
                "ответственность», «предусмотреть штраф», «определить порядок»."
            )
        source_text = "\n".join(
            part
            for part in (
                request.title,
                request.preamble,
                request.body,
                request.conclusion,
            )
            if part
        )
        request = self._sanitizer.sanitize(request)
        answers = self._sanitizer.sanitize_answers(answers)
        profile = self._catalog.get_profile(request.document_type)
        subtype_template: DraftSubtypeTemplate | None = None
        if request.subtype:
            await emit_progress(
                progress,
                "subtype",
                10,
                "Подбор шаблона подтипа",
            )
            try:
                subtype_template = self._subtypes.get(
                    request.document_type,
                    request.subtype,
                )
            except (FileNotFoundError, ValueError) as exc:
                raise DraftInputError(
                    f"Подтип «{request.subtype}» недоступен для выбранного "
                    "типа акта."
                ) from exc
        legal_context = None
        if self._legal_resolver is not None:
            await emit_progress(
                progress,
                "legal_context",
                15,
                "Подбор правовых оснований",
            )
            legal_context = await self._legal_resolver.resolve_for_create(
                request,
                answers=answers,
            )
        if self._legal_search is not None and legal_context is not None:
            await emit_progress(
                progress,
                "legal_search",
                25,
                "Поиск правового обоснования",
            )
            legal_context = await self._legal_search.enrich(
                legal_context,
                text=self._legal_search_text(request, answers),
            )
        await emit_progress(progress, "llm", 35, "Генерация JSON через LLM")
        raw_document = await self._generator.generate(
            request,
            answers=answers,
            legal_context=legal_context,
            subtype_template=subtype_template,
        )
        await emit_progress(progress, "validate", 65, "Валидация документа")
        document = self._validator.apply(
            raw_document,
            profile=profile,
            request=request,
        )
        if self._legal_validator is not None and legal_context is not None:
            document = self._legal_validator.apply(document, legal_context)
        document = self._completer.apply(document, profile=profile)
        document, renderable = self._readiness.apply(document)
        status = "needs_input" if document.missing_fields else "ready"

        draft_id = uuid4()
        pdf_path = (self._settings.draft_storage_dir / f"{draft_id}.pdf").resolve()
        await emit_progress(
            progress,
            "render_pdf",
            80,
            "Рендер PDF" if renderable else "Рендер PDF с пометкой о доработке",
        )
        await asyncio.to_thread(
            self._renderer.render,
            document,
            pdf_path,
            requires_revision=not renderable,
        )
        pdf_path_value = str(pdf_path)

        await emit_progress(progress, "save", 90, "Сохранение черновика")
        async with self._database.session() as session:
            return await DraftRepository(session).create(
                draft_id=draft_id,
                document_type=document.document_type.value,
                payload=document.model_dump(mode="json"),
                prompt=source_text,
                title=document.title,
                issuer=document.issuer,
                status=status,
                pdf_path=pdf_path_value,
            )

    def _legal_search_text(
        self,
        request: DraftCreateRequest,
        answers: dict[str, str] | None,
    ) -> str:
        parts = [
            request.title,
            request.preamble,
            request.body,
            request.conclusion,
        ]
        if answers:
            parts.extend(answers.values())
        return "\n".join(part for part in parts if part)
