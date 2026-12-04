"""Структурированная сводка по документу в шаблоне модуля парсера."""

import re

from ...schemas.review.act_document import ActDocument
from ...schemas.review.act_unit_kind import ActUnitKind
from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.review_finding import ReviewFinding
from ...schemas.review.review_summary import ReviewSummary
from ...schemas.review.review_summary_section import ReviewSummarySection
from ..analysis.text_summarizer import TextSummarizer

_SENTENCE_RE = re.compile(r"(?<=[.!?…])\s+")
_SPACE_RE = re.compile(r"\s+")
_DATE_RE = re.compile(
    r"\b\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|"
    r"августа|сентября|октября|ноября|декабря)\s+\d{4}"
    r"(?:\s*(?:года|г\.))?\b|\b\d{2}\.\d{2}\.\d{4}\b",
    re.IGNORECASE,
)
_DEADLINE_RE = re.compile(
    r"\b(?:в\s+течение|не\s+позднее|до)\s+\d+\s+"
    r"(?:рабочих\s+)?(?:дней|месяцев|лет|недель|числа)\b",
    re.IGNORECASE,
)
_PERIODICITY_RE = re.compile(
    r"\b(?:ежедневно|еженедельно|ежемесячно|ежеквартально|ежегодно)\b",
    re.IGNORECASE,
)
_AMOUNT_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:%|процент(?:а|ов)?|руб(?:лей|ля)?|"
    r"тыс(?:\.|яч)?|млн|млрд)\b",
    re.IGNORECASE,
)
_AFFECTED_MARKERS: tuple[str, ...] = (
    "граждан",
    "организац",
    "орган",
    "учрежден",
    "предпринимател",
    "получател",
    "работник",
    "налогоплательщик",
    "субсиди",
    "лиц",
)
_BODY_KINDS: set[ActUnitKind] = {
    ActUnitKind.ARTICLE,
    ActUnitKind.CHAPTER,
    ActUnitKind.CLAUSE,
    ActUnitKind.SUBCLAUSE,
    ActUnitKind.PARAGRAPH,
}
_SEVERITY_LABELS: dict[FindingSeverity, str] = {
    FindingSeverity.CRITICAL: "критично",
    FindingSeverity.MAJOR: "важно",
    FindingSeverity.MINOR: "некритично",
    FindingSeverity.INFO: "инфо",
}


class ReviewSummaryBuilder:
    """Собирает сводку по шаблону парсера: пять фиксированных разделов."""

    def __init__(self, summarizer: TextSummarizer) -> None:
        self._summarizer = summarizer

    def build(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> ReviewSummary:
        body = self._body_text(document)
        title = document.metadata.title or ""
        essence = self._summarizer.summarize(body or title, title=title or None)
        sections = [
            ReviewSummarySection(
                key="about",
                title="О документе",
                text=self._about(document),
            ),
            ReviewSummarySection(
                key="essence",
                title="Суть",
                text=essence or title or "Содержание документа не распознано.",
            ),
            ReviewSummarySection(
                key="affected",
                title="Кого касается",
                text=self._affected(body),
            ),
            ReviewSummarySection(
                key="terms_and_amounts",
                title="Сроки и суммы",
                text=self._terms_and_amounts(body),
            ),
            ReviewSummarySection(
                key="attention",
                title="На что обратить внимание",
                text=self._attention(document, findings),
            ),
        ]
        return ReviewSummary(
            short_summary=self._short_summary(
                essence or title,
                title=title,
            ),
            detailed_summary=self._detailed_summary(sections),
            sections=sections,
            method="heuristic",
        )

    def _about(self, document: ActDocument) -> str:
        metadata = document.metadata
        has_metadata = any(
            (
                metadata.printed_kind,
                metadata.issuer,
                metadata.document_date,
                metadata.registration_number,
                metadata.place,
                metadata.title,
            )
        )
        parts: list[str] = []
        if metadata.printed_kind:
            parts.append(self._sentence("Вид акта", metadata.printed_kind))
        if metadata.issuer:
            parts.append(self._sentence("Орган", metadata.issuer))
        if metadata.document_date:
            parts.append(self._sentence("Дата", metadata.document_date))
        if metadata.registration_number:
            parts.append(self._sentence("Номер", metadata.registration_number))
        elif has_metadata:
            parts.append("Номер: не указан.")
        if metadata.place:
            parts.append(self._sentence("Место", metadata.place))
        if metadata.title:
            parts.append(self._sentence("Название", metadata.title))
        return "\n".join(parts) or "Реквизиты документа не распознаны."

    def _affected(self, body: str) -> str:
        sentences = [
            sentence.strip()
            for sentence in _SENTENCE_RE.split(body)
            if sentence.strip()
        ]
        selected: list[str] = []
        for sentence in sentences:
            lowered = sentence.casefold()
            if any(marker in lowered for marker in _AFFECTED_MARKERS):
                selected.append(self._truncate(sentence, 320))
            if len(selected) >= 3:
                break
        if not selected:
            return "Круг лиц в тексте прямо не определён."
        return "\n".join(f"- {sentence}" for sentence in selected)

    def _terms_and_amounts(self, body: str) -> str:
        values: list[str] = []
        for pattern in (_DATE_RE, _DEADLINE_RE, _PERIODICITY_RE, _AMOUNT_RE):
            for match in pattern.finditer(body):
                value = _SPACE_RE.sub(" ", match.group(0)).strip()
                if value and value.casefold() not in {
                    item.casefold() for item in values
                }:
                    values.append(value)
        if not values:
            return "Сроки и суммы в тексте не указаны."
        return "; ".join(values[:12]) + "."

    def _attention(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> str:
        counts = {
            severity: sum(
                1 for finding in findings if finding.severity is severity
            )
            for severity in _SEVERITY_LABELS
        }
        lines = [
            (
                f"Критичных: {counts[FindingSeverity.CRITICAL]}, "
                f"важных: {counts[FindingSeverity.MAJOR]}, "
                f"некритичных: {counts[FindingSeverity.MINOR]}, "
                f"информационных: {counts[FindingSeverity.INFO]}."
            )
        ]
        for finding in findings[:5]:
            lines.append(
                f"- {finding.title} "
                f"({_SEVERITY_LABELS[finding.severity]})."
            )
        if len(findings) > 5:
            lines.append(f"- И ещё {len(findings) - 5} находок в отчёте.")
        if document.parse_quality.warnings:
            warnings = "; ".join(document.parse_quality.warnings)
            lines.append(f"Ограничения распознавания: {warnings}.")
        if not findings and not document.parse_quality.warnings:
            lines.append("Существенных замечаний не найдено.")
        return "\n".join(lines)

    def _short_summary(self, text: str, *, title: str) -> str:
        normalized = _SPACE_RE.sub(" ", text or title).strip()
        sentences = [
            sentence.strip()
            for sentence in _SENTENCE_RE.split(normalized)
            if sentence.strip()
        ]
        short = " ".join(sentences[:2]) if sentences else title
        return self._truncate(short, 300)

    def _detailed_summary(self, sections: list[ReviewSummarySection]) -> str:
        return "\n\n".join(
            f"## {section.title}\n{section.text}" for section in sections
        )

    def _body_text(self, document: ActDocument) -> str:
        return " ".join(
            unit.text
            for unit in document.units
            if unit.kind in _BODY_KINDS
            and not unit.path.startswith("/attachments/")
        )

    def _sentence(self, label: str, value: str) -> str:
        return f"{label}: {value.rstrip(' .;')}."

    def _truncate(self, value: str, limit: int) -> str:
        if len(value) <= limit:
            return value
        cut = value[: limit - 1].rstrip()
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        return cut + "…"
