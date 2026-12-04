"""Генерация JSON проекта акта через DeepSeek/OpenAI-совместимый API."""

import json
from datetime import date
from typing import Any

from pydantic import ValidationError

from ...core.config import Settings
from ...core.exceptions.draft_generation_error import DraftGenerationError
from ...schemas.drafts.draft_create_request import DraftCreateRequest
from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.draft_profile import DraftProfile
from ...schemas.drafts.draft_subtype_template import DraftSubtypeTemplate
from ...schemas.drafts.legal_context import LegalContext
from ..llm.client import LLMClient
from ..llm.prompts.draft_generation import (
    DRAFT_SYSTEM_PROMPT,
    build_draft_generation_prompt,
    build_draft_revision_prompt,
)
from .template_catalog import DraftTemplateCatalog


class DraftGenerator:
    """Просит LLM заполнить шаблон и валидирует результат Pydantic-схемой."""

    def __init__(
        self,
        client: LLMClient,
        catalog: DraftTemplateCatalog,
        settings: Settings,
    ) -> None:
        self._client = client
        self._catalog = catalog
        self._settings = settings

    async def generate(
        self,
        request: DraftCreateRequest,
        *,
        answers: dict[str, str] | None = None,
        legal_context: LegalContext | None = None,
        subtype_template: DraftSubtypeTemplate | None = None,
    ) -> DraftDocument:
        self._ensure_llm_configured()
        profile = self._catalog.get_profile(request.document_type)
        template = self._catalog.get_template(request.document_type)
        if subtype_template is not None:
            template = subtype_template.merge_into(template)
        user_prompt = build_draft_generation_prompt(
            profile=profile,
            template=template,
            request=request,
            answers=answers,
            legal_context=legal_context,
            subtype=subtype_template,
        )
        raw = await self._client.complete_json(
            system_prompt=DRAFT_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )
        payload = self._prepare_payload(
            raw,
            profile=profile,
            draft_year=request.draft_year,
            legal_context=legal_context,
            document_date=request.document_date,
            registration_number=request.registration_number,
            place=request.place,
            subtype=request.subtype
            or (subtype_template.id if subtype_template is not None else None),
        )
        return await self._validate_or_repair(
            payload,
            profile=profile,
            draft_year=request.draft_year,
            legal_context=legal_context,
            document_date=request.document_date,
            registration_number=request.registration_number,
            place=request.place,
            subtype=request.subtype
            or (subtype_template.id if subtype_template is not None else None),
        )

    async def revise(
        self,
        *,
        document: DraftDocument,
        instruction: str,
        answers: dict[str, str] | None = None,
        legal_context: LegalContext | None = None,
        subtype_template: DraftSubtypeTemplate | None = None,
    ) -> DraftDocument:
        self._ensure_llm_configured()
        profile = self._catalog.get_profile(document.document_type)
        template = self._catalog.get_template(document.document_type)
        if subtype_template is not None:
            template = subtype_template.merge_into(template)
        user_prompt = build_draft_revision_prompt(
            profile=profile,
            template=template,
            current_payload=document.model_dump(mode="json"),
            instruction=instruction,
            answers=answers,
            legal_context=legal_context,
            subtype=subtype_template,
        )
        raw = await self._client.complete_json(
            system_prompt=DRAFT_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )
        payload = self._prepare_payload(
            raw,
            profile=profile,
            draft_year=document.draft_year,
            legal_context=legal_context,
            document_date=document.document_date,
            registration_number=document.registration_number,
            place=document.place,
            subtype=document.subtype
            or (subtype_template.id if subtype_template is not None else None),
        )
        return await self._validate_or_repair(
            payload,
            profile=profile,
            draft_year=document.draft_year,
            legal_context=legal_context,
            document_date=document.document_date,
            registration_number=document.registration_number,
            place=document.place,
            subtype=document.subtype
            or (subtype_template.id if subtype_template is not None else None),
        )

    async def _validate_or_repair(
        self,
        payload: dict[str, Any],
        *,
        profile: DraftProfile,
        draft_year: int | None,
        legal_context: LegalContext | None = None,
        document_date: str | None = None,
        registration_number: str | None = None,
        place: str | None = None,
        subtype: str | None = None,
    ) -> DraftDocument:
        try:
            return DraftDocument.model_validate(payload)
        except ValidationError as exc:
            context_block = (
                "\n\nПравовой контекст:\n"
                + legal_context.model_dump_json(indent=2)
                if legal_context is not None
                else ""
            )
            repair_prompt = (
                "Предыдущий JSON не прошёл валидацию.\n"
                f"JSON:\n{json.dumps(payload, ensure_ascii=False)}\n"
                f"Ошибки:\n{exc}\n"
                f"{context_block}\n"
                "Верни исправленный полный JSON строго по шаблону."
            )
            repaired = await self._client.complete_json(
                system_prompt=DRAFT_SYSTEM_PROMPT,
                user_prompt=repair_prompt,
            )
            repaired_payload = self._prepare_payload(
                repaired,
                profile=profile,
                draft_year=draft_year,
                legal_context=legal_context,
                document_date=document_date,
                registration_number=registration_number,
                place=place,
                subtype=subtype,
            )
            try:
                return DraftDocument.model_validate(repaired_payload)
            except ValidationError as second_exc:
                raise DraftGenerationError(
                    "LLM не смогла вернуть корректный JSON проекта"
                ) from second_exc

    def _ensure_llm_configured(self) -> None:
        if not self._settings.llm_enabled or not self._settings.llm_api_key:
            raise DraftGenerationError(
                "LLM не настроена: включите LLM_ENABLED и заполните LLM_API_KEY"
            )

    def _prepare_payload(
        self,
        raw: dict[str, Any],
        *,
        profile: DraftProfile,
        draft_year: int | None,
        legal_context: LegalContext | None = None,
        document_date: str | None = None,
        registration_number: str | None = None,
        place: str | None = None,
        subtype: str | None = None,
    ) -> dict[str, Any]:
        payload = dict(raw)
        payload["schema_version"] = "0.1.0"
        payload["stage"] = "draft"
        payload["document_type"] = profile.document_type.value
        payload["subtype"] = subtype
        payload["issuer"] = profile.issuer
        payload["place"] = place or "Калининград"
        payload["document_date"] = document_date
        payload["registration_number"] = registration_number
        year = draft_year or payload.get("draft_year")
        payload["draft_year"] = year if isinstance(year, int) else date.today().year

        for key in (
            "legal_bases",
            "clauses",
            "attachments",
            "amendments",
            "source_facts",
            "missing_fields",
            "review_flags",
        ):
            if not isinstance(payload.get(key), list):
                payload[key] = []

        for key in ("signature_block", "executor", "explanatory_note"):
            if not isinstance(payload.get(key), dict):
                payload[key] = {}
        if legal_context is not None:
            payload["legal_context"] = legal_context.model_dump(mode="json")
        return payload
