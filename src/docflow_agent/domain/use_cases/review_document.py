"""Сборка полного отчёта проверки PDF-документа."""

from ...infrastructure.llm.reference_enricher import LLMReferenceEnricher
from ...infrastructure.parsing.pdf_act_loader import PdfActLoader
from ...infrastructure.parsing.publication_resolver import PublicationActResolver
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
from ..review.structure_checker import StructureChecker
from .detect_contradictions import DetectContradictionsUseCase
from .detect_external_conflicts import DetectExternalConflictsUseCase
from .review_references import ReviewReferencesUseCase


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
        reference_reviewer: ReviewReferencesUseCase | None = None,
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
        self._reference_reviewer = reference_reviewer or ReviewReferencesUseCase(
            reference_extractor,
            PublicationActResolver(),
            enricher=LLMReferenceEnricher(),
        )

    async def execute(
        self,
        data: bytes,
        *,
        source_file: str | None = None,
    ) -> ReviewReport:
        document = await self._loader.load(data, source_file=source_file)
        quality = self._gate.decide(document.parse_quality)
        if not quality.allowed:
            return self._blocked(document, quality)

        structure_findings = self._structure.check(document)
        requirements_report = self._requirements.check(
            document,
            self._requirements_catalog,
            structure_findings,
        )
        lexical_findings = self._lexical.check(document)
        contradiction_findings = await self._contradictions.execute(document)
        reference_infos, reference_findings = await self._reference_reviewer.execute(
            document
        )
        external_findings = await self._external.execute(
            document,
            self._norm_corpus.norms,
        )

        findings = [
            *structure_findings,
            *lexical_findings,
            *contradiction_findings,
            *reference_findings,
            *external_findings,
        ]
        if quality.mode is ParseQualityMode.LIMITED:
            findings.append(self._limited_quality_finding(document, quality))

        counts = self._scorer.counts(findings)
        status = self._scorer.status(findings, requirements_report, quality)
        scores = self._scorer.score(findings, requirements_report, quality)
        return ReviewReport(
            status=status,
            summary=self._summary(counts, status),
            document=self._document_summary(document),
            scores=scores,
            counts=counts,
            findings=findings,
            references=reference_infos,
            recommendations=self._recommendations.build(findings),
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
