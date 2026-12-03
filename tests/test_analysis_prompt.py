from docflow_agent.domain.analysis.importance_type import ImportanceType
from docflow_agent.infrastructure.llm.analysis_payload import LLMAnalysisPayload
from docflow_agent.infrastructure.llm.prompts.document_analysis import (
    DOCUMENT_ANALYSIS_SYSTEM_PROMPT,
    build_document_analysis_prompt,
)


def test_detailed_summary_prompt_is_structured() -> None:
    assert "## О документе" in DOCUMENT_ANALYSIS_SYSTEM_PROMPT
    assert "## Суть" in DOCUMENT_ANALYSIS_SYSTEM_PROMPT
    assert "## Кого касается" in DOCUMENT_ANALYSIS_SYSTEM_PROMPT
    assert "## Сроки и суммы" in DOCUMENT_ANALYSIS_SYSTEM_PROMPT
    assert "## На что обратить внимание" in DOCUMENT_ANALYSIS_SYSTEM_PROMPT


def test_prompt_contains_scoring_dimensions() -> None:
    assert "legal_force" in DOCUMENT_ANALYSIS_SYSTEM_PROMPT
    assert "impact_scope" in DOCUMENT_ANALYSIS_SYSTEM_PROMPT
    assert "subject_significance" in DOCUMENT_ANALYSIS_SYSTEM_PROMPT
    assert "critical_evidence" in DOCUMENT_ANALYSIS_SYSTEM_PROMPT


def test_prompt_contains_full_text() -> None:
    prompt = build_document_analysis_prompt(
        title="Тестовый документ",
        text="Уникальный текст документа 12345",
        doc_type="Приказ",
        authority="Министерство",
        region="Калининградская область",
        text_available=True,
    )

    assert "Уникальный текст документа 12345" in prompt


def test_prompt_marks_missing_text() -> None:
    prompt = build_document_analysis_prompt(
        title="Скан",
        text="",
        doc_type="Приказ",
        authority=None,
        region=None,
        text_available=False,
    )

    assert "не извлечён" in prompt


def test_llm_payload_accepts_scoring_dimensions() -> None:
    payload = LLMAnalysisPayload.model_validate(
        {
            "dimensions": {
                "legal_force": 20,
                "impact_scope": 15,
                "subject_significance": 15,
                "consequences": 10,
                "urgency": 5,
                "novelty": 6,
                "obligations": 5,
            },
            "importance_type": "financial",
            "importance_reason": "тарифы",
            "critical_evidence": [],
            "short_summary": "Установлены тарифы.",
            "detailed_summary": (
                "## О документе\nПриказ.\n"
                "## Суть\nУстановлены тарифы.\n"
                "## Кого касается\nПотребителей.\n"
                "## Сроки и суммы\nС 2027 года.\n"
                "## На что обратить внимание\nПроверить ставки."
            ),
        }
    )

    assert payload.importance_type is ImportanceType.FINANCIAL
    assert payload.dimensions.total() == 76
    assert payload.detailed_summary.startswith("## О документе")
