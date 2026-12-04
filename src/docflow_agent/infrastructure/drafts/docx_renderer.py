"""Сборка DOCX проекта правового акта по требованиям к оформлению."""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.document import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Length, Pt, RGBColor
from docx.text.paragraph import Paragraph

from ...core.exceptions.draft_render_error import DraftRenderError
from ...domain.drafts.line_end_guard import LineEndGuard
from ...domain.drafts.preamble_normalizer import PreambleNormalizer
from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.draft_profile import DraftProfile
from .template_catalog import DraftTemplateCatalog

_INSTRUMENTAL_KIND: dict[str, str] = {
    "федеральный закон": "Федеральным законом",
    "закон": "Законом",
    "кодекс": "Кодексом",
    "указ": "Указом",
    "постановление": "Постановлением",
    "распоряжение": "Распоряжением",
    "приказ": "Приказом",
}


class DraftDocxRenderer:
    """Собирает редактируемый DOCX в той же вёрстке, что и PDF."""

    def __init__(self, catalog: DraftTemplateCatalog) -> None:
        self._catalog = catalog
        self._preamble = PreambleNormalizer()
        self._line_end = LineEndGuard()

    def render(
        self,
        document: DraftDocument,
        output_path: Path,
        *,
        requires_revision: bool = False,
    ) -> None:
        profile = self._catalog.get_profile(document.document_type)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            doc = Document()
            self._setup_page(doc)
            self._setup_styles(doc)
            self._setup_footer(doc, requires_revision=requires_revision)
            if requires_revision:
                self._add_revision_warning(doc)
            self._add_header(doc, document, profile)
            self._add_body(doc, document, profile)
            self._add_signature_and_executor(doc, document)
            self._add_attachments(doc, document)
            doc.core_properties.title = document.title or profile.label
            doc.core_properties.author = profile.issuer
            doc.save(str(output_path))
        except Exception as exc:  # noqa: BLE001
            raise DraftRenderError(f"Ошибка вёрстки DOCX: {exc}") from exc

    def _setup_page(self, doc: DocxDocument) -> None:
        section = doc.sections[0]
        section.page_width = Cm(21)
        section.page_height = Cm(29.7)
        section.left_margin = Cm(3)
        section.right_margin = Cm(1)
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)

    def _setup_styles(self, doc: DocxDocument) -> None:
        normal = doc.styles["Normal"]
        normal.font.name = "Times New Roman"
        normal.font.size = Pt(14)
        normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        normal.paragraph_format.line_spacing = Pt(14)
        normal.paragraph_format.space_after = Pt(0)

    def _setup_footer(self, doc: DocxDocument, *, requires_revision: bool) -> None:
        footer = doc.sections[0].footer
        paragraph = footer.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if requires_revision:
            run = paragraph.add_run("ЧЕРНОВИК — ТРЕБУЕТ ДОРАБОТКИ\n")
            run.bold = True
            run.font.size = Pt(8)
            run.font.color.rgb = RGBColor(0xB0, 0x00, 0x20)
        self._add_page_field(paragraph)

    def _add_page_field(self, paragraph: Paragraph) -> None:
        run = paragraph.add_run()
        begin = OxmlElement("w:fldChar")
        begin.set(qn("w:fldCharType"), "begin")
        instruction = OxmlElement("w:instrText")
        instruction.set(qn("xml:space"), "preserve")
        instruction.text = "PAGE"
        end = OxmlElement("w:fldChar")
        end.set(qn("w:fldCharType"), "end")
        run._r.append(begin)
        run._r.append(instruction)
        run._r.append(end)
        run.font.size = Pt(10)

    def _add_revision_warning(self, doc: DocxDocument) -> None:
        self._paragraph(
            doc,
            "ПРОЕКТ ТРЕБУЕТ ДОРАБОТКИ",
            bold=True,
            size=15,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            color=RGBColor(0xB0, 0x00, 0x20),
            space_after=2,
        )
        self._paragraph(
            doc,
            "Документ не готов к принятию: заполните недостающие поля.",
            size=10,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            color=RGBColor(0xB0, 0x00, 0x20),
            space_after=8,
        )

    def _add_header(
        self,
        doc: DocxDocument,
        document: DraftDocument,
        profile: DraftProfile,
    ) -> None:
        self._paragraph(
            doc,
            profile.issuer.upper(),
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
        )
        self._paragraph(
            doc,
            profile.printed_kind,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
        )
        registration = self._registration_line(document)
        if registration:
            self._paragraph(
                doc,
                registration,
                bold=True,
                align=WD_ALIGN_PARAGRAPH.CENTER,
            )
        self._paragraph(doc, "", space_after=10)
        self._paragraph(doc, self._place_and_year(document), size=12)
        self._paragraph(
            doc,
            document.title or "ПРОЕКТ",
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            space_before=8,
            space_after=8,
        )

    def _add_body(
        self,
        doc: DocxDocument,
        document: DraftDocument,
        profile: DraftProfile,
    ) -> None:
        preamble = self._preamble_text(document)
        if preamble:
            self._paragraph(doc, preamble, first_line_indent=Cm(1.25), justify=True)
        elif document.legal_bases:
            self._paragraph(
                doc,
                self._legal_bases_preamble(document),
                first_line_indent=Cm(1.25),
                justify=True,
            )

        if profile.operative_formula and not self._has_operative_formula(
            preamble,
            profile.operative_formula,
        ):
            self._paragraph(
                doc,
                profile.operative_formula,
                first_line_indent=Cm(1.25),
                justify=True,
            )

        current_section: str | None = None
        for clause in document.clauses:
            section = clause.section or "body"
            if current_section is not None and section != current_section:
                self._paragraph(doc, "", space_after=6)
            current_section = section
            text = f"{clause.number}. {clause.text or ''}".strip()
            self._paragraph(doc, text, first_line_indent=Cm(1.25), justify=True)
            for subclause in clause.subclauses:
                number = str(subclause.number or "").strip().rstrip(".)")
                prefix = f"{number}. " if number else ""
                sub_text = f"{prefix}{subclause.text or ''}".strip()
                self._paragraph(
                    doc,
                    sub_text,
                    first_line_indent=Cm(1.25),
                    justify=True,
                )

        if document.amendments:
            self._paragraph(doc, "", space_after=6)
            for amendment in document.amendments:
                parts = [
                    amendment.act,
                    amendment.revision,
                    amendment.unit,
                    amendment.operation,
                    amendment.new_text,
                ]
                text = " ".join(part for part in parts if part)
                if text:
                    self._paragraph(
                        doc,
                        text,
                        first_line_indent=Cm(1.25),
                        justify=True,
                    )

    def _add_signature_and_executor(
        self,
        doc: DocxDocument,
        document: DraftDocument,
    ) -> None:
        block = document.signature_block
        if block.position or block.name:
            self._paragraph(doc, "", space_after=18)
            table = doc.add_table(rows=1, cols=2)
            table.autofit = False
            table.columns[0].width = Cm(10)
            table.columns[1].width = Cm(7)
            left = table.cell(0, 0).paragraphs[0]
            left.add_run(self._protected(block.position or ""))
            right = table.cell(0, 1).paragraphs[0]
            right.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            right_text = f"____________ / {block.name}" if block.name else "____________"
            right.add_run(self._protected(right_text))
        executor_line = self._executor_line(document)
        if executor_line:
            self._paragraph(doc, "", space_after=12)
            self._paragraph(doc, executor_line, size=8)

    def _add_attachments(
        self,
        doc: DocxDocument,
        document: DraftDocument,
    ) -> None:
        for attachment in document.attachments:
            doc.add_page_break()
            self._paragraph(
                doc,
                attachment.mark or "ПРИЛОЖЕНИЕ",
                bold=True,
                align=WD_ALIGN_PARAGRAPH.CENTER,
            )
            if attachment.title:
                self._paragraph(
                    doc,
                    attachment.title,
                    bold=True,
                    align=WD_ALIGN_PARAGRAPH.CENTER,
                    space_after=8,
                )
            if attachment.text:
                self._paragraph(
                    doc,
                    attachment.text,
                    first_line_indent=Cm(1.25),
                    justify=True,
                )

    def _protected(self, text: str) -> str:
        protected = self._line_end.protect(text)
        if self._line_end.has_forbidden_ending(protected):
            raise DraftRenderError(
                "Абзац заканчивается служебным словом: " + protected[-80:]
            )
        return protected

    def _paragraph(
        self,
        doc: DocxDocument,
        text: str,
        *,
        bold: bool = False,
        size: int = 14,
        align: WD_ALIGN_PARAGRAPH | None = None,
        first_line_indent: Length | None = None,
        left_indent: Length | None = None,
        space_before: int = 0,
        space_after: int = 0,
        justify: bool = False,
        color: RGBColor | None = None,
    ) -> Paragraph:
        paragraph = doc.add_paragraph()
        if align is not None:
            paragraph.alignment = align
        elif justify:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if first_line_indent is not None:
            paragraph.paragraph_format.first_line_indent = first_line_indent
        if left_indent is not None:
            paragraph.paragraph_format.left_indent = left_indent
        if space_before:
            paragraph.paragraph_format.space_before = Pt(space_before)
        if space_after:
            paragraph.paragraph_format.space_after = Pt(space_after)
        run = paragraph.add_run(self._protected(text))
        run.bold = bold
        run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color
        return paragraph

    def _registration_line(self, document: DraftDocument) -> str:
        parts: list[str] = []
        if document.document_date:
            date = document.document_date.strip()
            if not date.casefold().startswith("от "):
                date = f"от {date}"
            parts.append(date)
        if document.registration_number:
            parts.append(f"№ {document.registration_number.strip()}")
        return " ".join(parts)

    def _place_and_year(self, document: DraftDocument) -> str:
        place = (document.place or "Калининград").strip()
        return f"{place}, {document.draft_year}"

    def _executor_line(self, document: DraftDocument) -> str:
        executor = document.executor
        parts = [executor.full_name, executor.phone, executor.department]
        value = ", ".join(part for part in parts if part)
        return f"Исполнитель: {value}" if value else ""

    def _legal_bases_preamble(self, document: DraftDocument) -> str:
        bases = []
        for base in document.legal_bases:
            kind = self._instrumental_kind(base.kind)
            date = self._format_date(base.date)
            number = self._clean_number(base.number)
            title = (base.title or "").strip()
            parts: list[str] = []
            if kind:
                parts.append(kind)
            if date:
                parts.append(f"от {date}" if kind else date)
            if number:
                parts.append(f"№ {number}" if kind or date else number)
            if title:
                parts.append(f"«{title}»")
            value = " ".join(parts)
            if value:
                bases.append(value)
        if not bases:
            return ""
        return f"В соответствии с {'; '.join(bases)}."

    def _preamble_text(self, document: DraftDocument) -> str:
        preamble = self._preamble.normalize(document.preamble) or ""
        citation = self._legal_bases_preamble(document)
        if not citation:
            return preamble
        lowered = preamble.casefold()
        if any(
            base.number and base.number.casefold() in lowered
            for base in document.legal_bases
        ):
            return preamble
        if any(
            base.title and base.title.casefold() in lowered
            for base in document.legal_bases
        ):
            return preamble
        return f"{citation} {preamble}".strip()

    def _format_date(self, value: str | None) -> str | None:
        if not value:
            return None
        text = value.strip()
        match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text)
        if match:
            year, month, day = match.groups()
            return f"{day}.{month}.{year}"
        return text

    def _clean_number(self, value: str | None) -> str | None:
        if not value:
            return None
        text = value.strip()
        if text.casefold().startswith("№"):
            text = text[1:].strip()
        return text or None

    def _instrumental_kind(self, value: str | None) -> str | None:
        if not value:
            return None
        text = value.strip()
        return _INSTRUMENTAL_KIND.get(text.casefold(), text)

    def _has_operative_formula(
        self,
        preamble: str | None,
        formula: str,
    ) -> bool:
        if not preamble:
            return False
        return preamble.rstrip().lower().endswith(formula.rstrip().lower())
