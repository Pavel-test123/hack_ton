"""Сборка DOCX с применёнными правками."""

import io
import re

from docx import Document as DocxDocument
from docx.shared import Pt

from ...schemas.review.fix_item import FixItem


class FixedDocumentBuilder:
    """Применяет предложенные правки к тексту и собирает DOCX."""

    def build(
        self,
        source_text: str,
        *,
        source_file: str | None,
        items: list[FixItem],
    ) -> tuple[bytes, int]:
        corrected = source_text
        applied = 0
        for item in items:
            if not item.suggested:
                continue
            corrected, replaced = self._replace(
                corrected,
                item.original,
                item.suggested,
            )
            if replaced:
                applied += 1

        document = DocxDocument()
        normal = document.styles["Normal"]
        normal.font.name = "Times New Roman"
        normal.font.size = Pt(12)

        document.add_heading("Исправленная версия документа", level=1)
        if source_file:
            document.add_paragraph(f"Исходный файл: {source_file}")
        document.add_paragraph(
            "Документ сформирован автоматически. Перед использованием "
            "проверьте юридически значимые формулировки."
        )
        document.add_paragraph(f"Применено правок: {applied}.")
        document.add_paragraph("")

        for line in corrected.splitlines():
            text = line.strip()
            if text:
                document.add_paragraph(text)

        document.add_page_break()
        document.add_heading("Журнал правок", level=1)
        for index, item in enumerate(items, start=1):
            document.add_heading(f"{index}. {item.title}", level=2)
            if item.target:
                document.add_paragraph(f"Место: {item.target}")
            if item.original:
                document.add_paragraph(f"Было: {item.original}")
            if item.suggested:
                document.add_paragraph(f"Предлагается: {item.suggested}")
            else:
                document.add_paragraph("Предлагается: требуется ручная правка.")
            if item.explanation:
                document.add_paragraph(f"Почему: {item.explanation}")
            if item.requires_legal_review:
                document.add_paragraph("Требуется проверка юриста.")

        buffer = io.BytesIO()
        document.save(buffer)
        return buffer.getvalue(), applied

    def _replace(
        self,
        text: str,
        original: str | None,
        suggested: str,
    ) -> tuple[str, bool]:
        if not original:
            return text, False
        candidates = [
            original,
            original.strip("…").strip(),
            re.sub(r"\s+", " ", original).strip(),
        ]
        for candidate in candidates:
            if candidate and candidate in text:
                return text.replace(candidate, suggested, 1), True

        pattern = re.compile(r"\s+".join(re.escape(part) for part in original.split()))
        if pattern.search(text):
            return pattern.sub(suggested, text, count=1), True
        return text, False
