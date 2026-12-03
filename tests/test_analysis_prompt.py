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


def test_llm_payload_accepts_structured_summary() -> None:
    payload = LLMAnalysisPayload.model_validate(
        {
            "importance": "important",
            "importance_score": 70,
            "importance_type": "financial",
            "importance_reason": "тарифы",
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
    assert payload.detailed_summary.startswith("## О документе")
