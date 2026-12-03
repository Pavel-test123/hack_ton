from types import SimpleNamespace
from uuid import uuid4

from docflow_agent.core.config import Settings
from docflow_agent.domain.analysis.heuristic_document_analyzer import (
    HeuristicDocumentAnalyzer,
)
from docflow_agent.domain.analysis.importance_classifier import ImportanceClassifier
from docflow_agent.domain.analysis.text_summarizer import TextSummarizer
from docflow_agent.domain.use_cases import analyze_document as analyze_module
from docflow_agent.domain.use_cases.analyze_document import AnalyzeDocumentUseCase


class FakeRepo:
    document = SimpleNamespace(
        id=uuid4(),
        external_id="doc-1",
        title="Постановление о бюджете",
        text=(
            "Правительство утвердило бюджет региона. "
            "Расходы на здравоохранение увеличиваются. "
            "Дополнительные средства направлены на жильё."
        ),
        doc_type="Постановление",
        authority="Правительство Калининградской области",
        region="Калининградская область",
    )
    saved = None

    def __init__(self, session) -> None:
        self._session = session

    async def get(self, document_id):
        return self.document

    async def save_analysis(self, document_id, analysis):
        type(self).saved = analysis
        return self.document


class FakeSession:
    async def __aenter__(self):
        return object()

    async def __aexit__(self, *args):
        return False


class FakeDatabase:
    def session(self):
        return FakeSession()


async def test_analyze_uses_heuristic_when_llm_disabled(monkeypatch) -> None:
    FakeRepo.saved = None
    monkeypatch.setattr(analyze_module, "DocumentRepository", FakeRepo)
    settings = Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        llm_enabled=False,
        analysis_enabled=True,
    )
    use_case = AnalyzeDocumentUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        settings,
        HeuristicDocumentAnalyzer(
            ImportanceClassifier(),
            TextSummarizer(max_sentences=2, max_chars=400),
        ),
        None,  # type: ignore[arg-type]
    )

    result = await use_case.analyze(FakeRepo.document.id)

    assert result is FakeRepo.document
    assert FakeRepo.saved is not None
    assert FakeRepo.saved.method == "heuristic"
    assert FakeRepo.saved.summary
