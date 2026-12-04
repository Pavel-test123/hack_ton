"""Дополнение проекта нейтральными официальными формулировками."""

from typing import Any

from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.draft_profile import DraftProfile
from ...schemas.drafts.draft_type import DraftType
from ...schemas.drafts.review_flag import ReviewFlag
from .placeholder_detector import PlaceholderDetector

_NOUN_FORMS: dict[DraftType, dict[str, str | bool]] = {
    DraftType.GOVERNMENT_RESOLUTION: {
        "nominative": "постановление",
        "genitive": "постановления",
        "masculine": False,
        "effective": "со дня его официального опубликования",
    },
    DraftType.GOVERNMENT_ORDER: {
        "nominative": "распоряжение",
        "genitive": "распоряжения",
        "masculine": False,
        "effective": "со дня его подписания",
    },
    DraftType.GOVERNOR_DECREE: {
        "nominative": "указ",
        "genitive": "указа",
        "masculine": True,
        "effective": "со дня его официального опубликования",
    },
    DraftType.GOVERNOR_ORDER: {
        "nominative": "распоряжение",
        "genitive": "распоряжения",
        "masculine": False,
        "effective": "со дня его подписания",
    },
}

_GENERIC_TITLES: dict[DraftType, str] = {
    DraftType.GOVERNMENT_RESOLUTION: (
        "О внесении изменений в отдельные правовые акты "
        "Калининградской области"
    ),
    DraftType.GOVERNMENT_ORDER: (
        "О мерах по реализации отдельных положений законодательства "
        "Калининградской области"
    ),
    DraftType.GOVERNOR_DECREE: (
        "О внесении изменений в отдельные указы Губернатора "
        "Калининградской области"
    ),
    DraftType.GOVERNOR_ORDER: (
        "О мерах по реализации отдельных положений законодательства "
        "Калининградской области"
    ),
}

_NEUTRAL_PREAMBLE = (
    "В соответствии с действующим законодательством Российской Федерации "
    "и Калининградской области"
)
_NEUTRAL_PREAMBLE_ORDER = (
    "В целях реализации действующего законодательства Российской Федерации "
    "и Калининградской области"
)
_DEFAULT_SIGNER = "Губернатор Калининградской области"


class DraftCompleter:
    """Заполняет структуру акта нейтральным официальным текстом."""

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
    ) -> DraftDocument:
        data = document.model_dump(mode="json")
        changed = False

        if not self._placeholders.is_meaningful_title(data.get("title")):
            data["title"] = _GENERIC_TITLES[profile.document_type]
            self._remove_missing(data, {"/title"})
            changed = True

        if not self._has_preamble(data):
            data["preamble"] = self._neutral_preamble(profile)
            changed = True

        if self._complete_clauses(data, profile):
            self._remove_missing(data, {"/clauses", "/clauses/0/text"})
            changed = True

        signature = data.setdefault("signature_block", {})
        if not self._placeholders.is_meaningful_text(
            signature.get("position"),
            min_length=3,
            min_words=1,
        ):
            signature["position"] = _DEFAULT_SIGNER
            self._remove_missing(data, {"/signature_block"})
            changed = True

        executor = data.setdefault("executor", {})
        if not self._placeholders.is_meaningful_text(
            executor.get("department"),
            min_length=3,
            min_words=1,
        ):
            executor["department"] = profile.issuer
            self._remove_missing(data, {"/executor"})
            changed = True

        if changed:
            data["review_flags"] = self._add_neutral_flag(data)
        return DraftDocument.model_validate(data)

    def _has_preamble(self, data: dict[str, Any]) -> bool:
        preamble = data.get("preamble")
        return isinstance(preamble, str) and self._placeholders.is_meaningful_text(
            preamble,
            min_length=10,
            min_words=2,
        )

    def _neutral_preamble(self, profile: DraftProfile) -> str:
        if profile.document_type in {
            DraftType.GOVERNMENT_ORDER,
            DraftType.GOVERNOR_ORDER,
        }:
            return _NEUTRAL_PREAMBLE_ORDER
        return _NEUTRAL_PREAMBLE

    def _complete_clauses(
        self,
        data: dict[str, Any],
        profile: DraftProfile,
    ) -> bool:
        nouns = _NOUN_FORMS[profile.document_type]
        clauses: list[dict[str, Any]] = [
            clause
            for clause in data.get("clauses") or []
            if isinstance(clause, dict)
        ]
        changed = False

        if not clauses:
            clauses.append(
                self._clause(
                    1,
                    self._main_clause(nouns, str(data.get("title") or "")),
                )
            )
            changed = True

        lower_text = " ".join(
            str(clause.get("text") or "").casefold() for clause in clauses
        )
        if "вступает в силу" not in lower_text:
            clauses.append(
                self._clause(
                    len(clauses) + 1,
                    self._effective_clause(nouns),
                    section="conclusion",
                )
            )
            changed = True

        validity = str(data.get("validity_term") or "").strip()
        lower_text = " ".join(
            str(clause.get("text") or "").casefold() for clause in clauses
        )
        validity_present = (
            "действует" in lower_text
            or "продлен" in lower_text
            or "срок действия" in lower_text
            or (validity and validity.casefold() in lower_text)
        )
        if validity and not validity_present:
            clauses.append(
                self._clause(
                    len(clauses) + 1,
                    self._validity_clause(nouns, validity),
                    section="conclusion",
                )
            )
            changed = True

        lower_text = " ".join(
            str(clause.get("text") or "").casefold() for clause in clauses
        )
        if "опубликован" not in lower_text:
            clauses.append(
                self._clause(
                    len(clauses) + 1,
                    self._publication_clause(nouns),
                    section="conclusion",
                )
            )
            changed = True

        if "контроль" not in lower_text:
            clauses.append(
                self._clause(
                    len(clauses) + 1,
                    self._control_clause(nouns),
                    section="conclusion",
                )
            )
            changed = True

        for index, clause in enumerate(clauses, start=1):
            clause["number"] = index
            clause.setdefault("id", f"clause-{index}")
            clause.setdefault("kind", "other")
            clause.setdefault("section", "body")
            clause.setdefault("subclauses", [])
        data["clauses"] = clauses
        return changed

    def _main_clause(
        self,
        nouns: dict[str, str | bool],
        title: str,
    ) -> str:
        lowered = title.casefold()
        if "внесении изменений" in lowered:
            return (
                "Внести изменения в отдельные правовые акты "
                "Калининградской области."
            )
        if "мерах по реализации" in lowered:
            genitive = str(nouns["genitive"])
            return (
                f"Утвердить план мероприятий по реализации настоящего "
                f"{genitive}."
            )
        for prefix, action in (
            ("о порядке ", "Утвердить порядок "),
            ("о правилах ", "Утвердить правила "),
            ("о мерах ", "Утвердить меры "),
            ("о требованиях ", "Установить требования "),
            ("о запрете ", "Установить запрет "),
        ):
            if lowered.startswith(prefix):
                return f"{action}{title[len(prefix):].strip()}."
        genitive = str(nouns["genitive"])
        return f"Утвердить основные направления реализации настоящего {genitive}."

    def _effective_clause(self, nouns: dict[str, str | bool]) -> str:
        nominative = str(nouns["nominative"])
        effective = str(nouns["effective"])
        if nouns["masculine"]:
            return f"Настоящий {nominative} вступает в силу {effective}."
        return f"Настоящее {nominative} вступает в силу {effective}."

    def _control_clause(self, nouns: dict[str, str | bool]) -> str:
        genitive = str(nouns["genitive"])
        return (
            f"Контроль за исполнением настоящего {genitive} возложить "
            "на руководителя органа исполнительной власти Калининградской "
            "области, ответственного за его реализацию."
        )

    def _validity_clause(
        self,
        nouns: dict[str, str | bool],
        validity: str,
    ) -> str:
        nominative = str(nouns["nominative"])
        genitive = str(nouns["genitive"])
        term = validity.strip()
        lowered = term.casefold()
        if lowered.startswith("продл"):
            for prefix in (
                "продлевает действие",
                "продлить действие",
                "продлевает",
                "продлить",
                "продлено",
                "продлена",
            ):
                if lowered.startswith(prefix):
                    term = term[len(prefix):].strip()
                    break
            if term and not term.casefold().startswith("до "):
                term = f"до {term}"
            return f"Действие настоящего {genitive} продлено {term}."
        if not lowered.startswith("до "):
            term = f"до {term}"
        return f"Настоящее {nominative} действует {term}."

    def _publication_clause(self, nouns: dict[str, str | bool]) -> str:
        nominative = str(nouns["nominative"])
        return f"Настоящее {nominative} подлежит официальному опубликованию."

    def _clause(
        self,
        number: int,
        text: str,
        *,
        section: str = "body",
    ) -> dict[str, Any]:
        return {
            "id": f"clause-{number}",
            "number": number,
            "kind": "other",
            "section": section,
            "text": text,
            "subclauses": [],
        }

    def _add_neutral_flag(self, data: dict[str, Any]) -> list[dict[str, Any]]:
        flags = {
            flag.get("code"): flag
            for flag in data.get("review_flags") or []
            if isinstance(flag, dict) and flag.get("code")
        }
        flags.setdefault(
            "NEUTRAL_BOILERPLATE_USED",
            ReviewFlag(
                code="NEUTRAL_BOILERPLATE_USED",
                message=(
                    "Часть документа заполнена нейтральными официальными "
                    "формулировками. Проверьте содержание и уточните реквизиты."
                ),
            ).model_dump(mode="json"),
        )
        flags.pop("CONTENT_INSUFFICIENT", None)
        return list(flags.values())

    def _remove_missing(self, data: dict[str, Any], paths: set[str]) -> None:
        data["missing_fields"] = [
            item
            for item in data.get("missing_fields") or []
            if item.get("path") not in paths
        ]
        if not data["missing_fields"]:
            data["review_flags"] = [
                flag
                for flag in data.get("review_flags") or []
                if flag.get("code") != "MISSING_FIELDS"
            ]
