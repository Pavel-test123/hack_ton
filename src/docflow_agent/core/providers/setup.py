"""Dishka-провайдеры и сборка контейнера зависимостей."""

from collections.abc import AsyncIterator

from dishka import AsyncContainer, Provider, Scope, provide
from dishka import make_async_container as make_dishka_container

from ...domain.analysis.extractive_document_answerer import ExtractiveDocumentAnswerer
from ...domain.analysis.heuristic_document_analyzer import HeuristicDocumentAnalyzer
from ...domain.analysis.importance_classifier import ImportanceClassifier
from ...domain.analysis.text_summarizer import TextSummarizer
from ...domain.drafts.draft_completer import DraftCompleter
from ...domain.drafts.draft_readiness_checker import DraftReadinessChecker
from ...domain.drafts.draft_validator import DraftValidator
from ...domain.drafts.legal_basis_search import LegalBasisSearch
from ...domain.drafts.legal_basis_validator import LegalBasisValidator
from ...domain.drafts.legal_context_resolver import LegalContextResolver
from ...domain.drafts.request_sanitizer import DraftRequestSanitizer
from ...domain.review.act_registry import ActRegistry
from ...domain.review.claim_extractor import ClaimExtractor
from ...domain.review.contradiction_candidate_generator import (
    ContradictionCandidateGenerator,
)
from ...domain.review.document_type_classifier import DocumentTypeClassifier
from ...domain.review.heuristic_contradiction_judge import (
    HeuristicContradictionJudge,
)
from ...domain.review.heuristic_external_conflict_judge import (
    HeuristicExternalConflictJudge,
)
from ...domain.review.lexical_checker import LexicalChecker
from ...domain.review.norm_retriever import NormRetriever
from ...domain.review.parse_quality_assessor import ParseQualityAssessor
from ...domain.review.parse_quality_gate import ParseQualityGate
from ...domain.review.recommendation_builder import RecommendationBuilder
from ...domain.review.reference_batch_builder import ReferenceBatchBuilder
from ...domain.review.reference_checker import ReferenceChecker
from ...domain.review.reference_extractor import ReferenceExtractor
from ...domain.review.reference_info_builder import ReferenceInfoBuilder
from ...domain.review.reference_merger import ReferenceMerger
from ...domain.review.requirements_checker import RequirementsChecker
from ...domain.review.review_scorer import ReviewScorer
from ...domain.review.review_summary_builder import ReviewSummaryBuilder
from ...domain.review.structure_checker import StructureChecker
from ...domain.use_cases.analyze_document import AnalyzeDocumentUseCase
from ...domain.use_cases.ask_documents import AskDocumentUseCase
from ...domain.use_cases.cleanup_expired_data import CleanupExpiredDataUseCase
from ...domain.use_cases.detect_contradictions import DetectContradictionsUseCase
from ...domain.use_cases.detect_external_conflicts import (
    DetectExternalConflictsUseCase,
)
from ...domain.use_cases.extract_draft_example import ExtractDraftExampleUseCase
from ...domain.use_cases.generate_draft import GenerateDraftUseCase
from ...domain.use_cases.generate_press_release import GeneratePressReleaseUseCase
from ...domain.use_cases.ingest_basis_document import IngestBasisDocumentUseCase
from ...domain.use_cases.ingest_document import IngestDocumentUseCase
from ...domain.use_cases.review_document import ReviewDocumentUseCase
from ...domain.use_cases.review_local_documents import ReviewLocalDocumentsUseCase
from ...domain.use_cases.review_references import ReviewReferencesUseCase
from ...domain.use_cases.revise_draft import ReviseDraftUseCase
from ...infrastructure.drafts.docx_renderer import DraftDocxRenderer
from ...infrastructure.drafts.draft_generator import DraftGenerator
from ...infrastructure.drafts.legal_reference_extractor import (
    LegalReferenceExtractor,
)
from ...infrastructure.drafts.legal_registry import LegalRegistry
from ...infrastructure.drafts.pdf_renderer import DraftPdfRenderer
from ...infrastructure.drafts.press_release_generator import PressReleaseGenerator
from ...infrastructure.drafts.subtype_catalog import DraftSubtypeCatalog
from ...infrastructure.drafts.template_catalog import DraftTemplateCatalog
from ...infrastructure.http.client import HttpClient
from ...infrastructure.llm.client import LLMClient
from ...infrastructure.llm.contradiction_judge import LLMContradictionJudge
from ...infrastructure.llm.document_analyzer import LLMDocumentAnalyzer
from ...infrastructure.llm.document_answerer import DocumentAnswerer
from ...infrastructure.llm.external_conflict_judge import LLMExternalConflictJudge
from ...infrastructure.llm.legal_basis_searcher import LLMLegalBasisSearcher
from ...infrastructure.llm.recommendation_writer import LLMRecommendationWriter
from ...infrastructure.llm.reference_enricher import LLMReferenceEnricher
from ...infrastructure.parsing.act_normalizer import ActDocumentNormalizer
from ...infrastructure.parsing.govru import GovRuSource
from ...infrastructure.parsing.pdf_act_loader import PdfActLoader
from ...infrastructure.parsing.pravo import PravoSource
from ...infrastructure.parsing.publication_resolver import PublicationActResolver
from ...infrastructure.postgres.database import Database
from ...infrastructure.review.review_store import ReviewStore
from ...infrastructure.rules.act_registry_catalog import ActRegistryCatalog
from ...infrastructure.rules.legal_basis_catalog import LegalBasisCatalog
from ...infrastructure.rules.norm_corpus_catalog import NormCorpusCatalog
from ...infrastructure.rules.requirements_catalog import RequirementsCatalog
from ...infrastructure.storage.local import LocalFileStorage
from ...schemas.review.act_registry_document import ActRegistryDocument
from ...schemas.review.norm_corpus_document import NormCorpusDocument
from ...schemas.review.requirements_document import RequirementsDocument
from ..config import Settings, get_settings
from ..retention_scheduler import PeriodicRetentionScheduler
from ..scheduler import PeriodicSyncScheduler


class AppProvider(Provider):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide(scope=Scope.APP)
    async def http_client(self, settings: Settings) -> AsyncIterator[HttpClient]:
        client = HttpClient(settings)
        try:
            yield client
        finally:
            await client.close()

    @provide(scope=Scope.APP)
    async def database(self, settings: Settings) -> AsyncIterator[Database]:
        database = Database(settings.database_url, echo=settings.debug)
        if settings.auto_create_tables:
            await database.create_all()
        try:
            yield database
        finally:
            await database.dispose()

    @provide(scope=Scope.APP)
    def storage(self, settings: Settings) -> LocalFileStorage:
        return LocalFileStorage(settings.storage_dir)

    @provide(scope=Scope.APP)
    async def llm_client(self, settings: Settings) -> AsyncIterator[LLMClient]:
        client = LLMClient(settings)
        try:
            yield client
        finally:
            await client.close()

    @provide(scope=Scope.APP)
    def importance_classifier(self) -> ImportanceClassifier:
        return ImportanceClassifier()

    @provide(scope=Scope.APP)
    def text_summarizer(self, settings: Settings) -> TextSummarizer:
        return TextSummarizer(
            max_sentences=settings.summary_max_sentences,
            max_chars=settings.summary_max_chars,
        )

    @provide(scope=Scope.APP)
    def heuristic_analyzer(
        self,
        classifier: ImportanceClassifier,
        summarizer: TextSummarizer,
    ) -> HeuristicDocumentAnalyzer:
        return HeuristicDocumentAnalyzer(classifier, summarizer)

    @provide(scope=Scope.APP)
    def llm_analyzer(
        self,
        client: LLMClient,
        settings: Settings,
    ) -> LLMDocumentAnalyzer:
        return LLMDocumentAnalyzer(client, settings)

    @provide(scope=Scope.APP)
    def analyze_use_case(
        self,
        database: Database,
        settings: Settings,
        heuristic: HeuristicDocumentAnalyzer,
        llm: LLMDocumentAnalyzer,
    ) -> AnalyzeDocumentUseCase:
        return AnalyzeDocumentUseCase(database, settings, heuristic, llm)

    @provide(scope=Scope.APP)
    def extractive_document_answerer(self) -> ExtractiveDocumentAnswerer:
        return ExtractiveDocumentAnswerer()

    @provide(scope=Scope.APP)
    def document_answerer(
        self,
        client: LLMClient,
        settings: Settings,
    ) -> DocumentAnswerer:
        return DocumentAnswerer(client, settings)

    @provide(scope=Scope.APP)
    def ask_document_use_case(
        self,
        database: Database,
        settings: Settings,
        llm: DocumentAnswerer,
        fallback: ExtractiveDocumentAnswerer,
    ) -> AskDocumentUseCase:
        return AskDocumentUseCase(database, settings, llm, fallback)

    @provide(scope=Scope.APP)
    def draft_catalog(self) -> DraftTemplateCatalog:
        return DraftTemplateCatalog()

    @provide(scope=Scope.APP)
    def draft_subtype_catalog(self) -> DraftSubtypeCatalog:
        return DraftSubtypeCatalog()

    @provide(scope=Scope.APP)
    def draft_validator(self) -> DraftValidator:
        return DraftValidator()

    @provide(scope=Scope.APP)
    def draft_readiness_checker(self) -> DraftReadinessChecker:
        return DraftReadinessChecker()

    @provide(scope=Scope.APP)
    def draft_request_sanitizer(self) -> DraftRequestSanitizer:
        return DraftRequestSanitizer()

    @provide(scope=Scope.APP)
    def draft_completer(self) -> DraftCompleter:
        return DraftCompleter()

    @provide(scope=Scope.APP)
    def draft_generator(
        self,
        client: LLMClient,
        catalog: DraftTemplateCatalog,
        settings: Settings,
    ) -> DraftGenerator:
        return DraftGenerator(client, catalog, settings)

    @provide(scope=Scope.APP)
    def press_release_generator(
        self,
        client: LLMClient,
        settings: Settings,
    ) -> PressReleaseGenerator:
        return PressReleaseGenerator(client, settings)

    @provide(scope=Scope.APP)
    def generate_press_release_use_case(
        self,
        database: Database,
        generator: PressReleaseGenerator,
    ) -> GeneratePressReleaseUseCase:
        return GeneratePressReleaseUseCase(database, generator)

    @provide(scope=Scope.APP)
    def legal_reference_extractor(
        self,
        client: LLMClient,
        settings: Settings,
    ) -> LegalReferenceExtractor:
        return LegalReferenceExtractor(client, settings)

    @provide(scope=Scope.APP)
    def legal_registry(self, database: Database) -> LegalRegistry:
        return LegalRegistry(database)

    @provide(scope=Scope.APP)
    def legal_context_resolver(
        self,
        extractor: LegalReferenceExtractor,
        registry: LegalRegistry,
    ) -> LegalContextResolver:
        return LegalContextResolver(extractor, registry)

    @provide(scope=Scope.APP)
    def legal_basis_validator(self) -> LegalBasisValidator:
        return LegalBasisValidator()

    @provide(scope=Scope.APP)
    def legal_basis_catalog(self) -> LegalBasisCatalog:
        return LegalBasisCatalog()

    @provide(scope=Scope.APP)
    def legal_basis_searcher(
        self,
        client: LLMClient,
        settings: Settings,
    ) -> LLMLegalBasisSearcher:
        return LLMLegalBasisSearcher(client, settings)

    @provide(scope=Scope.APP)
    def legal_basis_search(
        self,
        catalog: LegalBasisCatalog,
        searcher: LLMLegalBasisSearcher,
        registry: LegalRegistry,
    ) -> LegalBasisSearch:
        return LegalBasisSearch(catalog, searcher, registry)

    @provide(scope=Scope.APP)
    def draft_pdf_renderer(
        self,
        settings: Settings,
        catalog: DraftTemplateCatalog,
    ) -> DraftPdfRenderer:
        return DraftPdfRenderer(settings, catalog)

    @provide(scope=Scope.APP)
    def draft_docx_renderer(
        self,
        catalog: DraftTemplateCatalog,
    ) -> DraftDocxRenderer:
        return DraftDocxRenderer(catalog)

    @provide(scope=Scope.APP)
    def extract_draft_example(
        self,
        loader: PdfActLoader,
    ) -> ExtractDraftExampleUseCase:
        return ExtractDraftExampleUseCase(loader)

    @provide(scope=Scope.APP)
    def ingest_basis_document(
        self,
        database: Database,
        storage: LocalFileStorage,
        pdf_loader: PdfActLoader,
        example_loader: ExtractDraftExampleUseCase,
    ) -> IngestBasisDocumentUseCase:
        return IngestBasisDocumentUseCase(
            database,
            storage,
            pdf_loader,
            example_loader,
        )

    @provide(scope=Scope.APP)
    def generate_draft_use_case(
        self,
        database: Database,
        settings: Settings,
        catalog: DraftTemplateCatalog,
        generator: DraftGenerator,
        validator: DraftValidator,
        renderer: DraftPdfRenderer,
        legal_resolver: LegalContextResolver,
        legal_validator: LegalBasisValidator,
        legal_search: LegalBasisSearch,
        readiness: DraftReadinessChecker,
        sanitizer: DraftRequestSanitizer,
        completer: DraftCompleter,
        subtypes: DraftSubtypeCatalog,
    ) -> GenerateDraftUseCase:
        return GenerateDraftUseCase(
            database,
            settings,
            catalog,
            generator,
            validator,
            renderer,
            legal_resolver,
            legal_validator,
            legal_search,
            readiness,
            sanitizer,
            completer,
            subtypes=subtypes,
        )

    @provide(scope=Scope.APP)
    def revise_draft_use_case(
        self,
        database: Database,
        settings: Settings,
        catalog: DraftTemplateCatalog,
        generator: DraftGenerator,
        validator: DraftValidator,
        renderer: DraftPdfRenderer,
        legal_resolver: LegalContextResolver,
        legal_validator: LegalBasisValidator,
        legal_search: LegalBasisSearch,
        readiness: DraftReadinessChecker,
        sanitizer: DraftRequestSanitizer,
        completer: DraftCompleter,
        subtypes: DraftSubtypeCatalog,
    ) -> ReviseDraftUseCase:
        return ReviseDraftUseCase(
            database,
            settings,
            catalog,
            generator,
            validator,
            renderer,
            legal_resolver,
            legal_validator,
            legal_search,
            readiness,
            sanitizer,
            completer,
            subtypes=subtypes,
        )

    @provide(scope=Scope.APP)
    def act_document_normalizer(self) -> ActDocumentNormalizer:
        return ActDocumentNormalizer()

    @provide(scope=Scope.APP)
    def document_type_classifier(self) -> DocumentTypeClassifier:
        return DocumentTypeClassifier()

    @provide(scope=Scope.APP)
    def parse_quality_assessor(self) -> ParseQualityAssessor:
        return ParseQualityAssessor()

    @provide(scope=Scope.APP)
    def parse_quality_gate(self) -> ParseQualityGate:
        return ParseQualityGate()

    @provide(scope=Scope.APP)
    def pdf_act_loader(
        self,
        normalizer: ActDocumentNormalizer,
        classifier: DocumentTypeClassifier,
        assessor: ParseQualityAssessor,
        settings: Settings,
    ) -> PdfActLoader:
        return PdfActLoader(normalizer, classifier, assessor, settings)

    @provide(scope=Scope.APP)
    def claim_extractor(self) -> ClaimExtractor:
        return ClaimExtractor()

    @provide(scope=Scope.APP)
    def contradiction_candidate_generator(
        self,
    ) -> ContradictionCandidateGenerator:
        return ContradictionCandidateGenerator()

    @provide(scope=Scope.APP)
    def heuristic_contradiction_judge(self) -> HeuristicContradictionJudge:
        return HeuristicContradictionJudge()

    @provide(scope=Scope.APP)
    def llm_contradiction_judge(
        self,
        client: LLMClient,
    ) -> LLMContradictionJudge:
        return LLMContradictionJudge(client)

    @provide(scope=Scope.APP)
    def detect_contradictions_use_case(
        self,
        extractor: ClaimExtractor,
        generator: ContradictionCandidateGenerator,
        judge: LLMContradictionJudge,
        fallback: HeuristicContradictionJudge,
    ) -> DetectContradictionsUseCase:
        return DetectContradictionsUseCase(extractor, generator, judge, fallback)

    @provide(scope=Scope.APP)
    def structure_checker(self) -> StructureChecker:
        return StructureChecker()

    @provide(scope=Scope.APP)
    def requirements_document(self) -> RequirementsDocument:
        return RequirementsCatalog().load()

    @provide(scope=Scope.APP)
    def requirements_checker(self) -> RequirementsChecker:
        return RequirementsChecker()

    @provide(scope=Scope.APP)
    def lexical_checker(self) -> LexicalChecker:
        return LexicalChecker()

    @provide(scope=Scope.APP)
    def act_registry_document(self) -> ActRegistryDocument:
        return ActRegistryCatalog().load()

    @provide(scope=Scope.APP)
    def act_registry(self, document: ActRegistryDocument) -> ActRegistry:
        return ActRegistry(document.acts)

    @provide(scope=Scope.APP)
    def reference_extractor(self) -> ReferenceExtractor:
        return ReferenceExtractor()

    @provide(scope=Scope.APP)
    def reference_checker(self, registry: ActRegistry) -> ReferenceChecker:
        return ReferenceChecker(registry)

    @provide(scope=Scope.APP)
    def reference_info_builder(
        self,
        registry: ActRegistry,
    ) -> ReferenceInfoBuilder:
        return ReferenceInfoBuilder(registry)

    @provide(scope=Scope.APP)
    def reference_batch_builder(self) -> ReferenceBatchBuilder:
        return ReferenceBatchBuilder()

    @provide(scope=Scope.APP)
    def reference_merger(self) -> ReferenceMerger:
        return ReferenceMerger()

    @provide(scope=Scope.APP)
    def publication_act_resolver(
        self,
        http_client: HttpClient,
        settings: Settings,
    ) -> PublicationActResolver:
        return PublicationActResolver(
            base_url=settings.pravo_base_url,
            client=http_client.raw_client,
        )

    @provide(scope=Scope.APP)
    def llm_reference_enricher(self, client: LLMClient) -> LLMReferenceEnricher:
        return LLMReferenceEnricher(client)

    @provide(scope=Scope.APP)
    def llm_recommendation_writer(
        self,
        client: LLMClient,
    ) -> LLMRecommendationWriter:
        return LLMRecommendationWriter(client)

    @provide(scope=Scope.APP)
    def review_references_use_case(
        self,
        extractor: ReferenceExtractor,
        resolver: PublicationActResolver,
        enricher: LLMReferenceEnricher,
        batch_builder: ReferenceBatchBuilder,
        merger: ReferenceMerger,
    ) -> ReviewReferencesUseCase:
        return ReviewReferencesUseCase(
            extractor,
            resolver,
            enricher=enricher,
            batch_builder=batch_builder,
            merger=merger,
        )

    @provide(scope=Scope.APP)
    def review_local_documents_use_case(
        self,
        database: Database,
    ) -> ReviewLocalDocumentsUseCase:
        return ReviewLocalDocumentsUseCase(database)

    @provide(scope=Scope.APP)
    def norm_corpus_document(self) -> NormCorpusDocument:
        return NormCorpusCatalog().load()

    @provide(scope=Scope.APP)
    def norm_retriever(self) -> NormRetriever:
        return NormRetriever()

    @provide(scope=Scope.APP)
    def heuristic_external_conflict_judge(
        self,
    ) -> HeuristicExternalConflictJudge:
        return HeuristicExternalConflictJudge()

    @provide(scope=Scope.APP)
    def llm_external_conflict_judge(
        self,
        client: LLMClient,
    ) -> LLMExternalConflictJudge:
        return LLMExternalConflictJudge(client)

    @provide(scope=Scope.APP)
    def detect_external_conflicts_use_case(
        self,
        extractor: ClaimExtractor,
        retriever: NormRetriever,
        judge: LLMExternalConflictJudge,
        fallback: HeuristicExternalConflictJudge,
    ) -> DetectExternalConflictsUseCase:
        return DetectExternalConflictsUseCase(
            extractor,
            retriever,
            judge,
            fallback,
        )

    @provide(scope=Scope.APP)
    def review_scorer(self) -> ReviewScorer:
        return ReviewScorer()

    @provide(scope=Scope.APP)
    def recommendation_builder(self) -> RecommendationBuilder:
        return RecommendationBuilder()

    @provide(scope=Scope.APP)
    def review_summary_builder(
        self,
        summarizer: TextSummarizer,
    ) -> ReviewSummaryBuilder:
        return ReviewSummaryBuilder(summarizer)

    @provide(scope=Scope.APP)
    def review_document_use_case(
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
    ) -> ReviewDocumentUseCase:
        return ReviewDocumentUseCase(
            loader,
            gate,
            structure,
            requirements,
            requirements_catalog,
            lexical,
            contradictions,
            reference_extractor,
            reference_checker,
            reference_info_builder,
            external,
            norm_corpus,
            scorer,
            recommendations,
            reference_reviewer,
            recommendation_writer,
            summary_builder,
            local_reviewer,
        )

    @provide(scope=Scope.APP)
    def review_store(self, database: Database) -> ReviewStore:
        return ReviewStore(database)

    @provide(scope=Scope.APP)
    def cleanup_expired_data(
        self,
        database: Database,
        settings: Settings,
    ) -> CleanupExpiredDataUseCase:
        return CleanupExpiredDataUseCase(database, settings)

    @provide(scope=Scope.APP)
    def retention_scheduler(
        self,
        use_case: CleanupExpiredDataUseCase,
        settings: Settings,
    ) -> PeriodicRetentionScheduler:
        return PeriodicRetentionScheduler(
            use_case,
            settings.retention_check_interval_seconds,
        )

    @provide(scope=Scope.APP)
    def pravo_source(self, http: HttpClient, settings: Settings) -> PravoSource:
        return PravoSource(http, settings)

    @provide(scope=Scope.APP)
    def govru_source(self, http: HttpClient, settings: Settings) -> GovRuSource:
        return GovRuSource(http, settings)

    @provide(scope=Scope.APP)
    def ingest_use_case(
        self,
        database: Database,
        storage: LocalFileStorage,
        pravo: PravoSource,
        govru: GovRuSource,
        settings: Settings,
        analysis: AnalyzeDocumentUseCase,
    ) -> IngestDocumentUseCase:
        return IngestDocumentUseCase(
            database,
            storage,
            pravo,
            govru,
            settings,
            analysis,
        )

    @provide(scope=Scope.APP)
    def scheduler(
        self,
        use_case: IngestDocumentUseCase,
        settings: Settings,
    ) -> PeriodicSyncScheduler:
        return PeriodicSyncScheduler(use_case, settings.sync_interval_seconds)


def make_async_container(settings: Settings | None = None) -> AsyncContainer:
    return make_dishka_container(AppProvider(settings or get_settings()))
