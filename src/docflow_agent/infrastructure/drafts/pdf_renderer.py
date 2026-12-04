"""Сборка PDF проекта правового акта по требованиям к оформлению."""

import re
from functools import partial
from pathlib import Path
from xml.sax.saxutils import escape

import pymupdf
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.doctemplate import BaseDocTemplate

from ...core.config import Settings
from ...core.exceptions.draft_render_error import DraftRenderError
from ...domain.drafts.line_end_guard import LineEndGuard
from ...domain.drafts.preamble_normalizer import PreambleNormalizer
from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.draft_profile import DraftProfile
from .template_catalog import DraftTemplateCatalog

_FONT_CANDIDATES: dict[str, tuple[str, ...]] = {
    "regular": (
        "C:/Windows/Fonts/times.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    ),
    "bold": (
        "C:/Windows/Fonts/timesbd.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    ),
    "italic": (
        "C:/Windows/Fonts/timesi.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
    ),
    "bold_italic": (
        "C:/Windows/Fonts/timesbi.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf",
    ),
}

_INSTRUMENTAL_KIND: dict[str, str] = {
    "федеральный закон": "Федеральным законом",
    "закон": "Законом",
    "кодекс": "Кодексом",
    "указ": "Указом",
    "постановление": "Постановлением",
    "распоряжение": "Распоряжением",
    "приказ": "Приказом",
}


class DraftPdfRenderer:
    """Рисует A4-документ с полями, шрифтом и нумерацией по инструкции."""

    def __init__(self, settings: Settings, catalog: DraftTemplateCatalog) -> None:
        self._settings = settings
        self._catalog = catalog
        self._preamble = PreambleNormalizer()
        self._line_end = LineEndGuard()
        self._font_name = "DraftSerif"
        self._font_bold = "DraftSerif-Bold"
        self._register_fonts()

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
            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=A4,
                leftMargin=30 * mm,
                rightMargin=10 * mm,
                topMargin=20 * mm,
                bottomMargin=20 * mm,
                title=document.title or profile.label,
                author=profile.issuer,
            )
            story = self._build_story(document, profile)
            if requires_revision:
                story = [*self._revision_warning(), *story]
            page_callback = partial(
                self._draw_page_number,
                requires_revision=requires_revision,
            )
            doc.build(
                story,
                onFirstPage=page_callback,
                onLaterPages=page_callback,
            )
            self._check_line_endings(output_path)
        except Exception as exc:  # noqa: BLE001
            raise DraftRenderError(f"Ошибка вёрстки PDF: {exc}") from exc

    def _revision_warning(self) -> list[object]:
        warning = ParagraphStyle(
            "RevisionWarning",
            fontName=self._font_bold,
            fontSize=15,
            leading=18,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#b00020"),
            spaceAfter=1 * mm,
        )
        note = ParagraphStyle(
            "RevisionWarningNote",
            fontName=self._font_name,
            fontSize=10,
            leading=12,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#b00020"),
        )
        return [
            self._paragraph("ПРОЕКТ ТРЕБУЕТ ДОРАБОТКИ", warning),
            self._paragraph(
                "Документ не готов к принятию: заполните недостающие поля.",
                note,
            ),
            Spacer(1, 4 * mm),
        ]

    def _build_story(
        self,
        document: DraftDocument,
        profile: DraftProfile,
    ) -> list[object]:
        body = ParagraphStyle(
            "Body",
            fontName=self._font_name,
            fontSize=14,
            leading=14,
            firstLineIndent=12.5 * mm,
            alignment=TA_LEFT,
            spaceAfter=0,
        )
        header = ParagraphStyle(
            "Header",
            fontName=self._font_bold,
            fontSize=14,
            leading=16,
            alignment=TA_CENTER,
        )
        title = ParagraphStyle(
            "Title",
            fontName=self._font_bold,
            fontSize=14,
            leading=16,
            alignment=TA_CENTER,
            spaceBefore=4 * mm,
            spaceAfter=4 * mm,
        )
        signature = ParagraphStyle(
            "Signature",
            fontName=self._font_name,
            fontSize=14,
            leading=16,
            alignment=TA_LEFT,
        )
        executor = ParagraphStyle(
            "Executor",
            fontName=self._font_name,
            fontSize=8,
            leading=10,
            alignment=TA_LEFT,
        )
        attachment_title = ParagraphStyle(
            "AttachmentTitle",
            fontName=self._font_bold,
            fontSize=14,
            leading=16,
            alignment=TA_CENTER,
            spaceAfter=4 * mm,
        )

        story: list[object] = [
            self._paragraph(profile.issuer.upper(), header),
            self._paragraph(profile.printed_kind, header),
        ]
        registration_line = self._registration_line(document)
        if registration_line:
            story.append(self._paragraph(registration_line, header))
        story.extend(
            [
                Spacer(1, 5 * mm),
                self._place_and_year(document),
                self._paragraph(document.title or "ПРОЕКТ", title),
            ]
        )

        preamble = self._preamble_text(document)
        if preamble:
            story.append(self._paragraph(preamble, body))
        elif document.legal_bases:
            story.append(self._paragraph(self._legal_bases_preamble(document), body))

        if profile.operative_formula and not self._has_operative_formula(
            preamble,
            profile.operative_formula,
        ):
            story.append(self._paragraph(profile.operative_formula, body))

        current_section: str | None = None
        for clause in document.clauses:
            section = clause.section or "body"
            if current_section is not None and section != current_section:
                story.append(Spacer(1, 3 * mm))
            current_section = section
            text = f"{clause.number}. {clause.text or ''}".strip()
            story.append(self._paragraph(text, body))
            for subclause in clause.subclauses:
                number = str(subclause.number or "").strip().rstrip(".)")
                prefix = f"{number}. " if number else ""
                sub_text = f"{prefix}{subclause.text or ''}".strip()
                story.append(
                    self._paragraph(
                        sub_text,
                        ParagraphStyle(
                            "Subclause",
                            parent=body,
                            firstLineIndent=12.5 * mm,
                        ),
                    )
                )

        if document.amendments:
            story.append(Spacer(1, 4 * mm))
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
                    story.append(self._paragraph(text, body))

        story.extend(self._signature_story(document, signature))
        story.append(Spacer(1, 6 * mm))
        executor_line = self._executor_line(document)
        if executor_line:
            story.append(self._paragraph(executor_line, executor))

        for attachment in document.attachments:
            story.append(PageBreak())
            story.append(
                self._paragraph(
                    attachment.mark or "ПРИЛОЖЕНИЕ",
                    attachment_title,
                )
            )
            if attachment.title:
                story.append(self._paragraph(attachment.title, title))
            if attachment.text:
                story.append(self._paragraph(attachment.text, body))
        return story

    def _signature_story(
        self,
        document: DraftDocument,
        style: ParagraphStyle,
    ) -> list[object]:
        block = document.signature_block
        if not block.position and not block.name:
            return []
        left = block.position or ""
        right = f"____________ / {block.name}" if block.name else "____________"
        right_style = ParagraphStyle("Right", parent=style, alignment=TA_RIGHT)
        table = Table(
            [
                [
                    self._paragraph(left, style),
                    self._paragraph(right, right_style),
                ]
            ],
            colWidths=[100 * mm, 70 * mm],
        )
        table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        return [Spacer(1, 3 * 14), table]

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

    def _place_and_year(self, document: DraftDocument) -> Paragraph:
        style = ParagraphStyle(
            "Place",
            fontName=self._font_name,
            fontSize=12,
            leading=14,
            alignment=TA_LEFT,
        )
        place = (document.place or "Калининград").strip()
        return self._paragraph(f"{place}, {document.draft_year}", style)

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

    def _paragraph(self, text: str, style: ParagraphStyle) -> Paragraph:
        protected = self._line_end.protect(text)
        if self._line_end.has_forbidden_ending(protected):
            raise DraftRenderError(
                "Абзац заканчивается служебным словом: " + protected[-80:]
            )
        escaped = escape(protected).replace("\n", "<br/>")
        return Paragraph(escaped, style)

    def _check_line_endings(self, path: Path) -> None:
        lines: list[str] = []
        document = pymupdf.open(path)
        try:
            for page in document:
                for block in page.get_text("dict")["blocks"]:
                    for line in block.get("lines", []):
                        lines.append(
                            "".join(span["text"] for span in line["spans"])
                        )
        finally:
            document.close()

        forbidden = self._line_end.forbidden_lines(lines)
        if forbidden:
            preview = "; ".join(line.strip() for line in forbidden[:3])
            raise DraftRenderError(
                "Строка заканчивается служебным словом или тире: " + preview
            )

    def _draw_page_number(
        self,
        canvas: Canvas,
        doc: BaseDocTemplate,
        *,
        requires_revision: bool = False,
    ) -> None:
        canvas.saveState()
        if requires_revision:
            canvas.setFont(self._font_bold, 8)
            canvas.setFillColor(colors.HexColor("#b00020"))
            canvas.drawCentredString(
                A4[0] / 2,
                10 * mm,
                "ЧЕРНОВИК — ТРЕБУЕТ ДОРАБОТКИ",
            )
            canvas.setFillColor(colors.black)
        if doc.page > 1:
            canvas.setFont(self._font_name, 12)
            canvas.drawCentredString(A4[0] / 2, A4[1] - 10 * mm, str(doc.page))
        canvas.restoreState()

    def _register_fonts(self) -> None:
        custom = self._settings.draft_font_path
        regular = self._find_font("regular", custom)
        bold = self._find_font("bold", None) or regular
        italic = self._find_font("italic", None) or regular
        bold_italic = self._find_font("bold_italic", None) or bold

        pdfmetrics.registerFont(TTFont(self._font_name, regular))
        pdfmetrics.registerFont(TTFont(self._font_bold, bold))
        pdfmetrics.registerFont(TTFont("DraftSerif-Italic", italic))
        pdfmetrics.registerFont(TTFont("DraftSerif-BoldItalic", bold_italic))

    def _find_font(self, kind: str, custom: str | None) -> str | None:
        candidates = ((custom,) if custom and kind == "regular" else ()) + _FONT_CANDIDATES[kind]
        for candidate in candidates:
            path = Path(candidate)
            if path.exists():
                return str(path)
        if kind == "regular":
            raise DraftRenderError(
                "Не найден TTF-шрифт с поддержкой кириллицы. "
                "Укажите DRAFT_FONT_PATH."
            )
        return None
