"""Доменная логика проверки и нормализации проекта акта."""

from datetime import date
from typing import Any

from ...schemas.drafts.draft_create_request import DraftCreateRequest
from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.draft_profile import DraftProfile
from ...schemas.drafts.missing_field import MissingField
from ...schemas.drafts.review_flag import ReviewFlag


class DraftValidator:
    """Применяет обязательные правила и пересчитывает missing_fields."""

    def apply(
        self,
        document: DraftDocument,
        *,
        profile: DraftProfile,
        request: DraftCreateRequest | None = None,
    ) -> DraftDocument:
        data = document.model_dump(mode="json")
        data["stage"] = "draft"
        data["place"] = "Калининград"
        data["issuer"] = profile.issuer
        data["document_type"] = profile.document_type.value
        data["draft_year"] = (
            (request.draft_year if request else None)
            or document.draft_year
            or date.today().year
        )
        data["document_date"] = None
        data["registration_number"] = None

        if request and request.title:
            data["title"] = request.title.strip()
        if data.get("title"):
            data["title"] = str(data["title"]).strip().rstrip(".").strip()

        if request:
            self._apply_request_fields(data, request)
        self._normalize_clauses(data)
        self._sync_explanatory_note(data)

        missing = self._missing_fields(data)
        data["missing_fields"] = [item.model_dump(mode="json") for item in missing]
        data["review_flags"] = [
            flag.model_dump(mode="json") for flag in self._review_flags(missing)
        ]
        return DraftDocument.model_validate(data)

    def _apply_request_fields(
        self,
        data: dict[str, Any],
        request: DraftCreateRequest,
    ) -> None:
        executor = data.setdefault("executor", {})
        if request.executor_name:
            executor["full_name"] = request.executor_name
        if request.executor_phone:
            executor["phone"] = request.executor_phone
        if request.executor_department:
            executor["department"] = request.executor_department

        signature = data.setdefault("signature_block", {})
        if request.signer_position:
            signature["position"] = request.signer_position
        if request.signer_name:
            signature["name"] = request.signer_name

        if request.legal_bases and not data.get("legal_bases"):
            data["legal_bases"] = [{"title": request.legal_bases}]

    def _normalize_clauses(self, data: dict[str, Any]) -> None:
        clauses = [
            clause
            for clause in (data.get("clauses") or [])
            if not self._is_empty(clause.get("text"))
            or bool(clause.get("subclauses"))
        ]
        data["clauses"] = clauses
        for index, clause in enumerate(clauses, start=1):
            clause["number"] = index
            if not clause.get("id"):
                clause["id"] = f"clause-{index}"
            for sub_index, subclause in enumerate(clause.get("subclauses") or [], start=1):
                if not subclause.get("id"):
                    subclause["id"] = f"clause-{index}-{sub_index}"
                if not subclause.get("number"):
                    subclause["number"] = f"{index}.{sub_index}"

    def _sync_explanatory_note(self, data: dict[str, Any]) -> None:
        note = data.setdefault("explanatory_note", {})
        executor = data.get("executor") or {}
        signature = data.get("signature_block") or {}
        note["executor_name"] = note.get("executor_name") or executor.get("full_name")
        note["executor_phone"] = note.get("executor_phone") or executor.get("phone")
        note["signer_position"] = note.get("signer_position") or signature.get("position")
        note["signer_name"] = note.get("signer_name") or signature.get("name")

    def _missing_fields(self, data: dict[str, Any]) -> list[MissingField]:
        missing: list[MissingField] = []
        if self._is_empty(data.get("title")):
            missing.append(
                MissingField(path="/title", question="Каков предмет проекта?")
            )

        clauses = data.get("clauses") or []
        if not clauses or all(self._is_empty(clause.get("text")) for clause in clauses):
            missing.append(
                MissingField(
                    path="/clauses/0/text",
                    question="Какое решение нужно принять?",
                )
            )

        if not data.get("legal_bases"):
            missing.append(
                MissingField(
                    path="/legal_bases",
                    question="Каковы проверенные правовые основания и полномочия?",
                )
            )

        signature = data.get("signature_block") or {}
        if self._is_empty(signature.get("position")) or self._is_empty(
            signature.get("name")
        ):
            missing.append(
                MissingField(
                    path="/signature_block",
                    question="Кто уполномочен подписать проект?",
                )
            )

        executor = data.get("executor") or {}
        if self._is_empty(executor.get("full_name")) or self._is_empty(
            executor.get("phone")
        ):
            missing.append(
                MissingField(
                    path="/executor",
                    question="Кто исполнитель, каковы его ФИО и телефон?",
                )
            )

        note = data.get("explanatory_note") or {}
        checks = note.get("checks") or {}
        if self._is_empty(note.get("title")) and all(
            check.get("status", "unknown") == "unknown" for check in checks.values()
        ):
            missing.append(
                MissingField(
                    path="/explanatory_note",
                    question=(
                        "Укажите основания, суть, последствия и оцените "
                        "применимость пунктов чек-листа."
                    ),
                )
            )

        for index, attachment in enumerate(data.get("attachments") or []):
            if self._is_empty(attachment.get("text")):
                title = attachment.get("title") or f"№ {index + 1}"
                missing.append(
                    MissingField(
                        path=f"/attachments/{index}/text",
                        question=f"Заполните содержание приложения «{title}».",
                    )
                )
        return missing

    def _review_flags(self, missing: list[MissingField]) -> list[ReviewFlag]:
        flags = [
            ReviewFlag(
                code="LEGAL_REVIEW_REQUIRED",
                message=(
                    "Проверить вид акта, полномочия, основания, вступление в силу, "
                    "опубликование и комплектность по Регламенту."
                ),
            )
        ]
        if missing:
            flags.append(
                ReviewFlag(
                    code="MISSING_FIELDS",
                    message="В проекте остались незаполненные обязательные поля.",
                )
            )
        return flags

    def _is_empty(self, value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, str):
            return not value.strip()
        if isinstance(value, (list, dict)):
            return len(value) == 0
        return False
