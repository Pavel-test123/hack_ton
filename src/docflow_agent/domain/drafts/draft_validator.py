"""Доменная логика проверки и нормализации проекта акта."""

from datetime import date
from typing import Any

from ...schemas.drafts.draft_create_request import DraftCreateRequest
from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.draft_profile import DraftProfile
from ...schemas.drafts.missing_field import MissingField
from ...schemas.drafts.review_flag import ReviewFlag
from .placeholder_detector import PlaceholderDetector


class DraftValidator:
    """Применяет обязательные правила и пересчитывает missing_fields."""

    def __init__(
        self,
        placeholder_detector: PlaceholderDetector | None = None,
    ) -> None:
        self._placeholders = placeholder_detector or PlaceholderDetector()

    def apply(
        self,
        document: DraftDocument,
        *,
        profile: DraftProfile,
        request: DraftCreateRequest | None = None,
    ) -> DraftDocument:
        data = document.model_dump(mode="json")
        data["stage"] = "draft"
        request_place = request.place if request and request.place else None
        data["place"] = request_place or document.place or "Калининград"
        data["issuer"] = profile.issuer
        data["document_type"] = profile.document_type.value
        data["draft_year"] = (
            (request.draft_year if request else None)
            or document.draft_year
            or date.today().year
        )
        request_date = request.document_date if request else None
        request_number = request.registration_number if request else None
        data["document_date"] = request_date or document.document_date
        data["registration_number"] = (
            request_number or document.registration_number
        )
        request_validity = request.validity_term if request else None
        data["validity_term"] = request_validity or document.validity_term

        if request and request.title:
            self._set_title_from_request(data, request.title)
        self._normalize_title(data)

        if request:
            self._apply_request_fields(data, request)
            self._apply_structured_fallback(data, request)
            if request.structured:
                data["input_preamble"] = request.preamble
                data["input_body"] = request.body
                data["input_conclusion"] = request.conclusion
                data["input_validity_term"] = request.validity_term
        self._normalize_clauses(data)
        self._normalize_legal_bases(data)
        self._normalize_preamble(data)
        if (
            request
            and request.structured
            and not data.get("preamble")
            and request.preamble
        ):
            data["preamble"] = request.preamble.strip()
        self._sync_explanatory_note(data)

        missing = self._missing_fields(data)
        data["missing_fields"] = [item.model_dump(mode="json") for item in missing]
        data["review_flags"] = [
            flag.model_dump(mode="json")
            for flag in self._review_flags(data, missing)
        ]
        return DraftDocument.model_validate(data)

    def _set_title_from_request(
        self,
        data: dict[str, Any],
        title: str,
    ) -> None:
        if not self._placeholders.is_placeholder(title):
            data["title"] = title.strip()

    def _apply_request_fields(
        self,
        data: dict[str, Any],
        request: DraftCreateRequest,
    ) -> None:
        executor = data.setdefault("executor", {})
        if self._is_valid_name(request.executor_name):
            executor["full_name"] = request.executor_name.strip()
        if self._is_valid_phone(request.executor_phone):
            executor["phone"] = request.executor_phone.strip()
        if self._is_valid_position(request.executor_department):
            executor["department"] = request.executor_department.strip()

        signature = data.setdefault("signature_block", {})
        if self._is_valid_position(request.signer_position):
            signature["position"] = request.signer_position.strip()
        if self._is_valid_name(request.signer_name):
            signature["name"] = request.signer_name.strip()

    def _apply_structured_fallback(
        self,
        data: dict[str, Any],
        request: DraftCreateRequest,
    ) -> None:
        if not request.structured:
            return
        clauses = data.setdefault("clauses", [])
        body = (request.body or "").strip()
        meaningful = [
            clause
            for clause in clauses
            if isinstance(clause, dict)
            and len((clause.get("text") or "").strip()) >= 20
        ]
        if body and not meaningful:
            clauses.append({"section": "body", "text": body})
        conclusion = (request.conclusion or "").strip()
        if conclusion and not any(
            isinstance(clause, dict) and clause.get("section") == "conclusion"
            for clause in clauses
        ):
            clauses.append({"section": "conclusion", "text": conclusion})

    def _normalize_title(self, data: dict[str, Any]) -> None:
        title = data.get("title")
        if not isinstance(title, str):
            data["title"] = None
            return
        cleaned = title.strip().rstrip(".").strip()
        if not self._placeholders.is_meaningful_title(cleaned):
            data["title"] = None
            return
        data["title"] = cleaned

    def _normalize_preamble(self, data: dict[str, Any]) -> None:
        preamble = data.get("preamble")
        if not isinstance(preamble, str):
            data["preamble"] = None
            return
        cleaned = preamble.strip()
        if len(cleaned) < 10 or self._placeholders.is_placeholder(cleaned):
            data["preamble"] = None
            return
        data["preamble"] = cleaned

    def _normalize_legal_bases(self, data: dict[str, Any]) -> None:
        bases: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()
        for base in data.get("legal_bases") or []:
            if not isinstance(base, dict):
                continue
            title = base.get("title")
            number = base.get("number")
            has_title = isinstance(title, str) and not self._placeholders.is_placeholder(
                title
            )
            has_number = (
                isinstance(number, str)
                and not self._placeholders.is_placeholder(number)
            )
            if not has_title and not has_number:
                continue
            key = (
                self._normalize_key(title),
                self._normalize_key(number),
            )
            if key in seen:
                continue
            seen.add(key)
            bases.append(base)
        data["legal_bases"] = bases

    def _normalize_clauses(self, data: dict[str, Any]) -> None:
        clauses = [
            clause
            for clause in (data.get("clauses") or [])
            if self._is_substantive_clause(clause)
        ]
        for clause in clauses:
            clause["subclauses"] = [
                subclause
                for subclause in clause.get("subclauses") or []
                if self._placeholders.is_meaningful_text(
                    subclause.get("text"),
                    min_length=10,
                    min_words=2,
                )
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

    def _is_substantive_clause(self, clause: Any) -> bool:
        if not isinstance(clause, dict):
            return False
        if self._placeholders.is_meaningful_text(
            clause.get("text"),
            min_length=20,
            min_words=3,
        ):
            return True
        return any(
            self._placeholders.is_meaningful_text(
                subclause.get("text"),
                min_length=15,
                min_words=2,
            )
            for subclause in clause.get("subclauses") or []
            if isinstance(subclause, dict)
        )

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
        if not self._placeholders.is_meaningful_title(data.get("title")):
            missing.append(
                MissingField(
                    path="/title",
                    question=(
                        "Сформулируйте предмет проекта в виде «О ...»: "
                        "что именно регулируется."
                    ),
                )
            )

        substantive = [
            clause
            for clause in data.get("clauses") or []
            if self._is_substantive_clause(clause)
        ]
        if not substantive:
            missing.append(
                MissingField(
                    path="/clauses",
                    question=(
                        "Опишите конкретное решение: что установить, кому "
                        "адресовано, какой порядок или срок применить."
                    ),
                )
            )

        if not data.get("legal_bases"):
            missing.append(
                MissingField(
                    path="/legal_bases",
                    question=(
                        "Каковы проверенные правовые основания и полномочия? "
                        "Укажите реквизиты акта."
                    ),
                )
            )

        signature = data.get("signature_block") or {}
        if not self._is_valid_position(signature.get("position")) or not (
            self._is_valid_name(signature.get("name"))
        ):
            missing.append(
                MissingField(
                    path="/signature_block",
                    question="Кто уполномочен подписать проект?",
                )
            )

        executor = data.get("executor") or {}
        if not self._is_valid_name(executor.get("full_name")) or not (
            self._is_valid_phone(executor.get("phone"))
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

    def _review_flags(
        self,
        data: dict[str, Any],
        missing: list[MissingField],
    ) -> list[ReviewFlag]:
        flags: dict[str, ReviewFlag] = {
            "LEGAL_REVIEW_REQUIRED": ReviewFlag(
                code="LEGAL_REVIEW_REQUIRED",
                message=(
                    "Проверить вид акта, полномочия, основания, вступление в силу, "
                    "опубликование и комплектность по Регламенту."
                ),
            )
        }
        if missing:
            flags["MISSING_FIELDS"] = ReviewFlag(
                code="MISSING_FIELDS",
                message="В проекте остались незаполненные обязательные поля.",
            )
        if not self._placeholders.is_meaningful_title(data.get("title")) or not any(
            self._is_substantive_clause(clause)
            for clause in data.get("clauses") or []
        ):
            flags["CONTENT_INSUFFICIENT"] = ReviewFlag(
                code="CONTENT_INSUFFICIENT",
                message=(
                    "В проекте нет содержательной части: добавьте предмет "
                    "регулирования и конкретные пункты решения."
                ),
            )
        if not data.get("legal_bases"):
            flags["LEGAL_BASIS_NOT_FOUND"] = ReviewFlag(
                code="LEGAL_BASIS_NOT_FOUND",
                message=(
                    "Проверенное правовое основание не найдено. Укажите "
                    "реквизиты акта или выберите его из похожих актов."
                ),
            )
        return list(flags.values())

    def _is_valid_name(self, value: str | None) -> bool:
        return self._placeholders.is_meaningful_text(
            value,
            min_length=3,
            min_words=2,
        )

    def _is_valid_position(self, value: str | None) -> bool:
        return self._placeholders.is_meaningful_text(
            value,
            min_length=3,
            min_words=1,
        )

    def _is_valid_phone(self, value: str | None) -> bool:
        return self._placeholders.is_meaningful_phone(value)

    def _normalize_key(self, value: Any) -> str:
        if not isinstance(value, str):
            return ""
        return " ".join(value.casefold().replace("ё", "е").split())

    def _is_empty(self, value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, str):
            return not value.strip()
        if isinstance(value, (list, dict)):
            return len(value) == 0
        return False
