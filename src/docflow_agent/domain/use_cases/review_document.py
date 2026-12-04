"""Сборка полного отчёта проверки PDF-документа."""

from collections.abc import Awaitable, Callable

from ...infrastructure.llm.recommendation_writer import LLMRecommendationWriter
from ...infrastructure.parsing.pdf_act_loader import PdfActLoader
from ...schemas.review.act_document import ActDocument
from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.norm_corpus_document import NormCorpusDocument
from ...schemas.review.parse_quality_decision import ParseQualityDecision
from ...schemas.review.parse_quality_mode import ParseQualityMode
from ...schemas.review.requirements_document import RequirementsDocument
from ...schemas.review.requirements_report import RequirementsReport
from ...schemas.review.review_category import ReviewCategory
from ...schemas.review.review_counts import ReviewCounts
from ...schemas.review.review_coverage import ReviewCoverage
from ...schemas.review.review_document import ReviewDocument
from ...schemas.review.review_finding import ReviewFinding
from ...schemas.review.review_progress_event import ReviewProgressEvent
from ...schemas.review.review_report import ReviewReport
from ...schemas.review.review_status import ReviewStatus
from ..review.lexical_checker import LexicalChecker
from ..review.parse_quality_gate import ParseQualityGate
from ..review.recommendation_builder import RecommendationBuilder
from ..review.reference_checker import ReferenceChecker
from ..review.reference_extractor import ReferenceExtractor
from ..review.reference_info_builder import ReferenceInfoBuilder
from ..review.requirements_checker import RequirementsChecker
from ..review.review_scorer import ReviewScorer
from ..review.review_summary_builder import ReviewSummaryBuilder
from ..review.structure_checker import StructureChecker
from .detect_contradictions import DetectContradictionsUseCase
from .detect_external_conflicts import DetectExternalConflictsUseCase
from .review_local_documents import ReviewLocalDocumentsUseCase
from .review_references import ReviewReferencesUseCase

ReviewProgressCallback = Callable[[ReviewProgressEvent], Awaitable[None]]


class ReviewDocumentUseCase:
    """Запускает все проверки и собирает единый ReviewReport."""

    def __init__(
        self,
        loader: PdfActLoader,
        gate: ParseQualityGate,
        structure: StructureChecker,
        requirements: RequirementsChecker,
        requirements_catalog: RequirementsDocument,
        lexical: LexicalChecker,
        contradictions: DetectContradictionsUseCase,
        reference_extractor: ReferenceExtractor,
        reference_checker: ReferenceChecker,
        reference_info_builder: ReferenceInfoBuilder,
        external: DetectExternalConflictsUseCase,
        norm_corpus: NormCorpusDocument,
        scorer: ReviewScorer,
        recommendations: RecommendationBuilder,
        reference_reviewer: ReviewReferencesUseCase,
        recommendation_writer: LLMRecommendationWriter,
        summary_builder: ReviewSummaryBuilder,
        local_reviewer: ReviewLocalDocumentsUseCase,
    ) -> None:
        self._loader = loader
        self._gate = gate
        self._structure = structure
        self._requirements = requirements
        self._requirements_catalog = requirements_catalog
        self._lexical = lexical
        self._contradictions = contradictions
        self._reference_extractor = reference_extractor
        self._reference_checker = reference_checker
        self._reference_info_builder = reference_info_builder
        self._external = external
        self._norm_corpus = norm_corpus
        self._scorer = scorer
        self._recommendations = recommendations
        self._recommendation_writer = recommendation_writer
        self._reference_reviewer = reference_reviewer
        self._summary_builder = summary_builder
        self._local_reviewer = local_reviewer

    async def execute(
        self,
        data: bytes,
        *,
        source_file: str | None = None,
        progress: ReviewProgressCallback | None = None,
    ) -> ReviewReport:
        await self._emit(progress, "start", 0, "Загрузка PDF")
        document = await self._loader.load(data, source_file=source_file)
        await self._emit(progress, "parsed", 25, "PDF распознан")
        quality = self._gate.decide(document.parse_quality)
        await self._emit(
            progress,
            "parse_quality",
            30,
            f"Качество парсинга: {quality.mode.value}",
        )
        if not quality.allowed:
            report = self._blocked(document, quality)
            await self._emit(
                progress,
                "blocked",
                100,
                "Проверка заблокирована качеством парсинга",
            )
            return report

        await self._emit(progress, "structure", 40, "Проверка структуры")
        structure_findings = self._structure.check(document)
        await self._emit(progress, "requirements", 50, "Проверка требований")
        requirements_report = self._requirements.check(
            document,
            self._requirements_catalog,
            structure_findings,
        )
        await self._emit(progress, "lexical", 60, "Лексическая проверка")
        lexical_findings = self._lexical.check(document)
        await self._emit(
            progress,
            "internal_contradictions",
            70,
            "Поиск внутренних противоречий",
        )
        contradiction_findings = await self._contradictions.execute(document)
        await self._emit(
            progress,
            "references",
            80,
            "Проверка ссылок на внешние акты",
        )
        reference_infos, reference_findings = await self._reference_reviewer.execute(
            document
        )
        await self._emit(
            progress,
            "local_documents",
            85,
            "Поиск по локальной базе документов",
        )
        reference_infos, local_documents, local_findings = (
            await self._local_reviewer.execute(document, reference_infos)
        )
        await self._emit(
            progress,
            "external_semantic",
            90,
            "Смысловая сверка с внешними нормами",
        )
        external_findings = await self._external.execute(
            document,
            self._norm_corpus.norms,
        )
        await self._emit(progress, "scoring", 95, "Оценка и рекомендации")

        findings = [
            *structure_findings,
            *lexical_findings,
            *contradiction_findings,
            *reference_findings,
            *local_findings,
            *external_findings,
        ]
        if quality.mode is ParseQualityMode.LIMITED:
            findings.append(self._limited_quality_finding(document, quality))

        counts = self._scorer.counts(findings)
        status = self._scorer.status(findings, requirements_report, quality)
        scores = self._scorer.score(findings, requirements_report, quality)
        await self._emit(
            progress,
            "recommendations",
            98,
            "Формулирую рекомендации",
        )
        recommendations = self._recommendations.build(findings)
        recommendations = await self._recommendation_writer.rewrite(
            recommendations,
            findings,
        )
        await self._emit(progress, "summary", 99, "Готовлю сводку документа")
        return ReviewReport(
            status=status,
            summary=self._summary(counts, status),
            document_summary=self._summary_builder.build(document, findings),
            document=self._document_summary(document),
            scores=scores,
            counts=counts,
            findings=findings,
            references=reference_infos,
            local_documents=local_documents,
            recommendations=recommendations,
            coverage=self._coverage(document, quality, external_checked=True),
        )

    def _blocked(
        self,
        document: ActDocument,
        quality: ParseQualityDecision,
    ) -> ReviewReport:
        finding = ReviewFinding(
            id="P-001",
            category=ReviewCategory.PARSE_QUALITY,
            type="PARSE_QUALITY_BLOCKED",
            severity=FindingSeverity.CRITICAL,
            title="Документ не распознан",
            explanation="; ".join(quality.reasons),
            recommendation=(
                "Загрузить PDF с текстовым слоем или улучшить качество скана."
            ),
            confidence=1.0,
        )
        findings = [finding]
        requirements = RequirementsReport()
        counts = self._scorer.counts(findings)
        return ReviewReport(
            status=ReviewStatus.BLOCKED,
            summary=self._summary(counts, ReviewStatus.BLOCKED),
            document_summary=self._summary_builder.build(document, findings),
            document=self._document_summary(document),
            scores=self._scorer.score(findings, requirements, quality),
            counts=counts,
            findings=findings,
            recommendations=self._recommendations.build(findings),
            coverage=self._coverage(document, quality, external_checked=False),
        )

    def _limited_quality_finding(
        self,
        document: ActDocument,
        quality: ParseQualityDecision,
    ) -> ReviewFinding:
        warnings = document.parse_quality.warnings or quality.reasons
        return ReviewFinding(
            id="P-001",
            category=ReviewCategory.PARSE_QUALITY,
            type="PARSE_QUALITY_LIMITED",
            severity=FindingSeverity.MINOR,
            title="Проверка ограничена качеством распознавания",
            explanation="; ".join(warnings),
            recommendation="Сверить спорные фрагменты с оригиналом PDF.",
            confidence=1.0,
        )

    def _document_summary(self, document: ActDocument) -> ReviewDocument:
        return ReviewDocument(
            document_type=document.document_type,
            type_confidence=document.type_confidence,
            type_evidence=document.type_evidence,
            metadata=document.metadata,
            parse_quality=document.parse_quality,
            units_total=len(document.units),
        )

    def _coverage(
        self,
        document: ActDocument,
        quality: ParseQualityDecision,
        *,
        external_checked: bool,
    ) -> ReviewCoverage:
        checks = ["parse_quality", "type_detection"]
        if quality.allowed:
            checks.extend(
                [
                    "structure",
                    "requirements",
                    "lexical",
                    "internal_contradictions",
                    "external_references",
                    "local_documents",
                    "external_semantic",
                ]
            )
        limitations = [
            *self._norm_corpus.limitations,
            "Результат не является юридическим заключением.",
            *document.parse_quality.warnings,
        ]
        return ReviewCoverage(
            checks=checks,
            external_checked=external_checked,
            corpus_version="publication.pravo.gov.ru",
            corpus_acts=0,
            limitations=list(dict.fromkeys(limitations)),
        )

    def _summary(self, counts: ReviewCounts, status: ReviewStatus) -> str:
        return (
            f"Найдено {counts.total} находок: critical {counts.critical}, "
            f"major {counts.major}, minor {counts.minor}. "
            f"Статус: {status.value}."
        )

    async def _emit(
        self,
        progress: ReviewProgressCallback | None,
        stage: str,
        percent: int,
        message: str,
    ) -> None:
        if progress is not None:
            await progress(
                ReviewProgressEvent(
                    stage=stage,
                    percent=percent,
                    message=message,
                )
            )
