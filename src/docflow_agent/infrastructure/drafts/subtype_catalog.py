"""Каталог подтипов шаблонов проектов правовых актов."""

import json
from pathlib import Path
from typing import Any

from ...schemas.drafts.draft_subtype_summary import DraftSubtypeSummary
from ...schemas.drafts.draft_subtype_template import DraftSubtypeTemplate
from ...schemas.drafts.draft_type import DraftType


class DraftSubtypeCatalog:
    """Читает подтипы и отдаёт шаблон для пары «тип акта + подтип»."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self._data_dir = data_dir or Path(__file__).parent / "subtype_templates"
        self._index_path = self._data_dir / "pipeline" / "index.json"
        self._entries = self._load_index()

    def list_for(self, document_type: DraftType) -> list[DraftSubtypeSummary]:
        prefix = f"{document_type.value}."
        return [
            self._summary(entry)
            for key, entry in self._entries.items()
            if key.startswith(prefix)
        ]

    def list_all(self) -> list[DraftSubtypeSummary]:
        seen: set[str] = set()
        result: list[DraftSubtypeSummary] = []
        for entry in self._entries.values():
            subtype_id = Path(str(entry.get("subtype_file") or "")).stem
            if not subtype_id or subtype_id in seen:
                continue
            seen.add(subtype_id)
            result.append(self._summary(entry))
        return result

    def get(
        self,
        document_type: DraftType,
        subtype: str,
    ) -> DraftSubtypeTemplate:
        key = f"{document_type.value}.{subtype}"
        entry = self._entries.get(key)
        if entry is None:
            raise ValueError(
                f"Подтип «{subtype}» недоступен для типа "
                f"«{document_type.value}»"
            )

        subtype_path = self._resolve_subtype_path(entry)
        if not subtype_path.exists():
            raise FileNotFoundError(f"Файл подтипа не найден: {subtype_path}")
        source: dict[str, Any] = json.loads(
            subtype_path.read_text(encoding="utf-8")
        )
        variant = (source.get("variants") or {}).get(document_type.value)
        if not isinstance(variant, dict):
            raise ValueError(
                f"Подтип «{subtype}» не содержит вариант для "
                f"«{document_type.value}»"
            )

        return DraftSubtypeTemplate.model_validate(
            {
                "id": source.get("id") or subtype,
                "document_type": document_type,
                "label": source.get("label") or entry.get("label"),
                "short_label": source.get("short_label")
                or entry.get("short_label"),
                "description": source.get("description"),
                "when_to_use": source.get("when_to_use") or [],
                "not_for": source.get("not_for") or [],
                "priority": entry.get("priority") or source.get("priority"),
                "support": entry.get("support"),
                "placeholders": source.get("placeholders") or [],
                "generation_rules": source.get("generation_rules") or [],
                "risk_notes": source.get("risk_notes") or [],
                "title_template": variant.get("title_template"),
                "preamble_template": variant.get("preamble_template"),
                "clauses_template": variant.get("clauses_template") or [],
                "conclusion_template": variant.get("conclusion_template"),
                "attachments_template": variant.get("attachments_template")
                or [],
                "llm_template_patch": variant.get("llm_template_patch") or {},
                "request_template": variant.get("request_template") or {},
                "notes": variant.get("notes") or [],
            }
        )

    def _load_index(self) -> dict[str, dict[str, Any]]:
        if not self._index_path.exists():
            raise FileNotFoundError(
                f"Индекс подтипов не найден: {self._index_path}"
            )
        data: dict[str, Any] = json.loads(
            self._index_path.read_text(encoding="utf-8")
        )
        entries = data.get("entries")
        if not isinstance(entries, dict):
            raise ValueError("Некорректный индекс подтипов: нет entries")
        return {
            str(key): dict(value)
            for key, value in entries.items()
            if isinstance(value, dict)
        }

    def _resolve_subtype_path(self, entry: dict[str, Any]) -> Path:
        raw_path = str(entry.get("subtype_file") or "")
        if not raw_path:
            raise ValueError("В индексе подтипа не указан subtype_file")
        return (self._index_path.parent / raw_path).resolve()

    def _summary(self, entry: dict[str, Any]) -> DraftSubtypeSummary:
        subtype_file = str(entry.get("subtype_file") or "")
        return DraftSubtypeSummary(
            id=Path(subtype_file).stem if subtype_file else "",
            label=str(entry.get("label") or ""),
            short_label=entry.get("short_label"),
            priority=entry.get("priority"),
            support=entry.get("support"),
        )
