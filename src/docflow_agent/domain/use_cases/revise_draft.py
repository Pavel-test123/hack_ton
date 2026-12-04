"""Сценарий доработки проекта акта по свободной инструкции."""

import asyncio
from uuid import UUID

from ...core.config import Settings
from ...core.exceptions.draft_input_error import DraftInputError
from ...core.exceptions.draft_not_found import DraftNotFound
from ...infrastructure.drafts.draft_generator import DraftGenerator
from ...infrastructure.drafts.pdf_renderer import DraftPdfRenderer
from ...infrastructure.drafts.subtype_catalog import DraftSubtypeCatalog
from ...infrastructure.drafts.template_catalog import DraftTemplateCatalog
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.models.draft import Draft
from ...infrastructure.postgres.repositories.draft_repository import DraftRepository
from ...schemas.drafts.draft_document import DraftDocument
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


class ReviseDraftUseCase:
    """Применяет правки LLM, повышает версию и пересобирает PDF."""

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
        draft_id: UUID,
        *,
        instruction: str,
        answers: dict[str, str] | None = None,
        progress: ProgressCallback | None = None,
    ) -> Draft:
        await emit_progress(progress, "load", 5, "Загрузка черновика")
        issues = self._content_safety.check_text(instruction)
        if answers:
            issues.extend(
                self._content_safety.check_values(list(answers.values()))
            )
        if issues:
            raise DraftInputError(
                "Инструкция содержит недопустимые выражения ("
                + "; ".join(dict.fromkeys(issues))
                + "). Опишите изменение официальным языком."
            )
        answers = self._sanitizer.sanitize_answers(answers)
        async with self._database.session() as session:
            draft = await DraftRepository(session).get(draft_id)
        if draft is None:
            raise DraftNotFound()

        current = DraftDocument.model_validate(draft.payload)
        subtype_template: DraftSubtypeTemplate | None = None
        if current.subtype:
            await emit_progress(
                progress,
                "subtype",
                10,
                "Подбор шаблона подтипа",
            )
            try:
                subtype_template = self._subtypes.get(
                    current.document_type,
                    current.subtype,
                )
            except (FileNotFoundError, ValueError) as exc:
                raise DraftInputError(
                    f"Шаблон подтипа «{current.subtype}» недоступен."
                ) from exc
        legal_context = None
        if self._legal_resolver is not None:
            await emit_progress(
                progress,
                "legal_context",
                15,
                "Подбор правовых оснований",
            )
            legal_context = await self._legal_resolver.resolve_for_revision(
                current,
                instruction,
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
                text=self._legal_search_text(current, instruction, answers),
            )
        await emit_progress(progress, "llm", 35, "Доработка через LLM")
        revised = await self._generator.revise(
            document=current,
            instruction=instruction,
            answers=answers,
            legal_context=legal_context,
            subtype_template=subtype_template,
        )
        await emit_progress(progress, "validate", 65, "Валидация документа")
        profile = self._catalog.get_profile(revised.document_type)
        document = self._validator.apply(revised, profile=profile)
        if self._legal_validator is not None and legal_context is not None:
            document = self._legal_validator.apply(document, legal_context)
        document = self._completer.apply(document, profile=profile)
        document, renderable = self._readiness.apply(document)
        status = "needs_input" if document.missing_fields else "ready"

        pdf_path = (self._settings.draft_storage_dir / f"{draft.id}.pdf").resolve()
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

        await emit_progress(progress, "save", 90, "Сохранение новой версии")
        async with self._database.session() as session:
            updated = await DraftRepository(session).update_payload(
                draft_id,
                payload=document.model_dump(mode="json"),
                status=status,
                title=document.title,
                issuer=document.issuer,
                version=draft.version + 1,
                pdf_path=pdf_path_value,
            )
        if updated is None:
            raise DraftNotFound()
        return updated

    def _legal_search_text(
        self,
        document: DraftDocument,
        instruction: str,
        answers: dict[str, str] | None,
    ) -> str:
        parts = [
            document.title,
            document.preamble,
            instruction,
            *(clause.text or "" for clause in document.clauses),
            *(base.title or "" for base in document.legal_bases),
        ]
        if answers:
            parts.extend(answers.values())
        return "\n".join(part for part in parts if part)

    async def answer(
        self,
        draft_id: UUID,
        *,
        answers: dict[str, str],
        progress: ProgressCallback | None = None,
    ) -> Draft:
        return await self.execute(
            draft_id,
            instruction="Заполни поля по ответам пользователя и пересчитай missing_fields.",
            answers=answers,
            progress=progress,
        )
