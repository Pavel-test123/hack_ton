"""Проверка внешних ссылок по локальному реестру актов."""

import re
from datetime import date

from ...schemas.review.act_record import ActRecord
from ...schemas.review.act_status import ActStatus
from ...schemas.review.evidence_source import EvidenceSource
from ...schemas.review.finding_evidence import FindingEvidence
from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.normative_reference import NormativeReference
from ...schemas.review.review_category import ReviewCategory
from ...schemas.review.review_finding import ReviewFinding
from .act_registry import ActRegistry

_TOKEN_RE = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)


class ReferenceChecker:
    """Сверяет ссылку с реестром: наличие, статус, дата и редакция."""

    def __init__(self, registry: ActRegistry, today: date | None = None) -> None:
        self._registry = registry
        self._today = today or date.today()
        self._counter: int = 0

    def check(self, references: list[NormativeReference]) -> list[ReviewFinding]:
        self._counter = 0
        findings: list[ReviewFinding] = []
        for reference in references:
            findings.extend(self._check_one(reference))
        return findings

    def acts_count(self) -> int:
        return self._registry.count()

    def _check_one(self, reference: NormativeReference) -> list[ReviewFinding]:
        if not reference.number or reference.date is None:
            return [
                self._finding(
                    reference,
                    code="REFERENCE_INCOMPLETE",
                    severity=FindingSeverity.MINOR,
                    title="Неполные реквизиты ссылки",
                    explanation=(
                        "В ссылке не хватает номера или даты акта, "
                        "поэтому проверить её по реестру нельзя."
                    ),
                    recommendation="Указать вид, дату и номер акта.",
                )
            ]

        record = self._registry.find(reference)
        if record is None:
            return [
                self._finding(
                    reference,
                    code="REFERENCE_NOT_FOUND",
                    severity=FindingSeverity.MAJOR,
                    title="Ссылка на акт, которого нет в реестре",
                    explanation=(
                        f"В реестре не найден акт «{reference.act_type} "
                        f"от {reference.date_text} № {reference.number}»."
                    ),
                    recommendation="Проверить реквизиты акта или добавить его в реестр.",
                )
            ]

        if record.status is ActStatus.REPEALED:
            explanation = f"Акт «{record.title}» имеет статус «отменён»."
            if record.notes:
                explanation = f"{explanation} {record.notes}"
            return [
                self._finding(
                    reference,
                    code="REFERENCE_REPEALED",
                    severity=FindingSeverity.CRITICAL,
                    title="Ссылка на отменённый акт",
                    explanation=explanation,
                    recommendation="Заменить ссылку на действующий акт.",
                )
            ]

        if record.status is ActStatus.UNKNOWN:
            return [
                self._finding(
                    reference,
                    code="REFERENCE_NOT_VERIFIED",
                    severity=FindingSeverity.INFO,
                    title="Статус акта не подтверждён",
                    explanation=(
                        f"Для акта «{record.title}» статус в реестре не определён."
                    ),
                    recommendation="Проверить статус акта по официальному источнику.",
                )
            ]

        findings: list[ReviewFinding] = []
        if record.actual_to is not None and record.actual_to < self._today:
            findings.append(
                self._finding(
                    reference,
                    code="REFERENCE_OUTDATED",
                    severity=FindingSeverity.MAJOR,
                    title="Ссылка на устаревшую редакцию",
                    explanation=(
                        f"Акт действовал до {record.actual_to.isoformat()}, "
                        f"а проверка выполняется на {self._today.isoformat()}."
                    ),
                    recommendation="Проверить актуальную редакцию акта.",
                )
            )
        if record.actual_from is not None and record.actual_from > self._today:
            findings.append(
                self._finding(
                    reference,
                    code="REFERENCE_NOT_YET_ACTIVE",
                    severity=FindingSeverity.MAJOR,
                    title="Ссылка на ещё не вступивший в силу акт",
                    explanation=(
                        f"Акт вступает в силу только "
                        f"{record.actual_from.isoformat()}."
                    ),
                    recommendation="Проверить дату вступления акта в силу.",
                )
            )

        mismatch = self._mismatch(reference, record)
        if mismatch:
            findings.append(
                self._finding(
                    reference,
                    code="REFERENCE_DETAILS_MISMATCH",
                    severity=FindingSeverity.MAJOR,
                    title="Реквизиты ссылки не совпадают с реестром",
                    explanation=mismatch,
                    recommendation="Сверить дату, номер и заголовок акта.",
                )
            )
        return findings

    def _mismatch(
        self,
        reference: NormativeReference,
        record: ActRecord,
    ) -> str | None:
        parts: list[str] = []
        if record.date != reference.date:
            parts.append(
                f"дата в ссылке {reference.date_text}, "
                f"в реестре {record.date.isoformat()}"
            )
        if reference.title and record.title:
            if self._title_similarity(reference.title, record.title) < 0.35:
                parts.append(
                    f"заголовок в ссылке «{reference.title}», "
                    f"в реестре «{record.title}»"
                )
        if reference.issuer and record.issuer:
            if self._title_similarity(reference.issuer, record.issuer) < 0.35:
                parts.append(
                    f"автор в ссылке «{reference.issuer}», "
                    f"в реестре «{record.issuer}»"
                )
        return "; ".join(parts) if parts else None

    def _title_similarity(self, first: str, second: str) -> float:
        normalized_first = first.casefold()
        normalized_second = second.casefold()
        if normalized_first in normalized_second or normalized_second in normalized_first:
            return 1.0
        first_tokens = set(_TOKEN_RE.findall(normalized_first))
        second_tokens = set(_TOKEN_RE.findall(normalized_second))
        if not first_tokens or not second_tokens:
            return 0.0
        return len(first_tokens & second_tokens) / len(first_tokens | second_tokens)

    def _finding(
        self,
        reference: NormativeReference,
        *,
        code: str,
        severity: FindingSeverity,
        title: str,
        explanation: str,
        recommendation: str,
    ) -> ReviewFinding:
        self._counter += 1
        return ReviewFinding(
            id=f"RF-{self._counter:03d}",
            category=ReviewCategory.REFERENCE,
            type=code,
            severity=severity,
            title=title,
            evidence=[
                FindingEvidence(
                    source=EvidenceSource.DOCUMENT,
                    unit_id=reference.unit_id,
                    page_from=reference.page_from,
                    page_to=reference.page_to,
                    quote=reference.quote,
                    path=reference.path,
                    confidence=0.9,
                )
            ],
            requirement_id="R05",
            explanation=explanation,
            recommendation=recommendation,
            confidence=0.9,
            requires_legal_review=severity
            in {FindingSeverity.CRITICAL, FindingSeverity.MAJOR},
        )
