"""Доменная логика проверки документов."""

from .act_registry import ActRegistry
from .claim_extractor import ClaimExtractor
from .contradiction_candidate_generator import ContradictionCandidateGenerator
from .document_type_classifier import DocumentTypeClassifier
from .heuristic_contradiction_judge import HeuristicContradictionJudge
from .heuristic_external_conflict_judge import HeuristicExternalConflictJudge
from .lexical_checker import LexicalChecker
from .norm_retriever import NormRetriever
from .parse_quality_assessor import ParseQualityAssessor
from .parse_quality_gate import ParseQualityGate
from .recommendation_builder import RecommendationBuilder
from .reference_batch_builder import ReferenceBatchBuilder
from .reference_checker import ReferenceChecker
from .reference_extractor import ReferenceExtractor
from .reference_info_builder import ReferenceInfoBuilder
from .reference_merger import ReferenceMerger
from .requirements_checker import RequirementsChecker
from .review_scorer import ReviewScorer
from .structure_checker import StructureChecker

__all__ = [
    "ActRegistry",
    "ClaimExtractor",
    "ContradictionCandidateGenerator",
    "DocumentTypeClassifier",
    "HeuristicContradictionJudge",
    "HeuristicExternalConflictJudge",
    "LexicalChecker",
    "NormRetriever",
    "ParseQualityAssessor",
    "ParseQualityGate",
    "RecommendationBuilder",
    "ReferenceBatchBuilder",
    "ReferenceChecker",
    "ReferenceExtractor",
    "ReferenceInfoBuilder",
    "ReferenceMerger",
    "RequirementsChecker",
    "ReviewScorer",
    "StructureChecker",
]
