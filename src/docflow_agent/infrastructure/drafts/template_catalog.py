"""Каталог шаблонов проектов правовых актов."""

import json
from pathlib import Path
from typing import Any

from ...schemas.drafts.draft_profile import DraftProfile
from ...schemas.drafts.draft_type import DraftType

_PROFILE_DATA: dict[DraftType, dict[str, Any]] = {
    DraftType.GOVERNMENT_RESOLUTION: {
        "label": "Постановление Правительства Калининградской области",
        "issuer": "Правительство Калининградской области",
        "printed_kind": "ПОСТАНОВЛЕНИЕ",
        "operative_formula": "Правительство Калининградской области постановляет:",
        "number_suffix": "-п",
    },
    DraftType.GOVERNMENT_ORDER: {
        "label": "Распоряжение Правительства Калининградской области",
        "issuer": "Правительство Калининградской области",
        "printed_kind": "РАСПОРЯЖЕНИЕ",
        "operative_formula": None,
        "number_suffix": "-рп",
    },
    DraftType.GOVERNOR_DECREE: {
        "label": "Указ Губернатора Калининградской области",
        "issuer": "Губернатор Калининградской области",
        "printed_kind": "УКАЗ",
        "operative_formula": "постановляю:",
        "number_suffix": "-у",
    },
    DraftType.GOVERNOR_ORDER: {
        "label": "Распоряжение Губернатора Калининградской области",
        "issuer": "Губернатор Калининградской области",
        "printed_kind": "РАСПОРЯЖЕНИЕ",
        "operative_formula": None,
        "number_suffix": "-р",
    },
}

_REQUIRED_FIELDS: list[str] = [
    "title",
    "clauses",
    "legal_bases",
    "signature_block",
    "executor",
]


class DraftTemplateCatalog:
    """Читает JSON-шаблоны и отдаёт профили для API и генератора."""

    def __init__(self, templates_dir: Path | None = None) -> None:
        self._templates_dir = templates_dir or Path(__file__).parent / "templates"

    def list_profiles(self) -> list[DraftProfile]:
        return [self.get_profile(document_type) for document_type in DraftType]

    def get_profile(self, document_type: DraftType) -> DraftProfile:
        data = _PROFILE_DATA[document_type]
        return DraftProfile(
            document_type=document_type,
            label=data["label"],
            issuer=data["issuer"],
            printed_kind=data["printed_kind"],
            operative_formula=data["operative_formula"],
            number_suffix=data["number_suffix"],
            required_fields=list(_REQUIRED_FIELDS),
        )

    def get_template(self, document_type: DraftType) -> dict[str, Any]:
        path = self._templates_dir / f"{document_type.value}.json"
        if not path.exists():
            raise FileNotFoundError(f"Шаблон не найден: {path}")
        template: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return template
