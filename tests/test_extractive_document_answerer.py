from docflow_agent.domain.analysis.extractive_document_answerer import (
    ExtractiveDocumentAnswerer,
)

TEXT = (
    "Постановление вступает в силу с 1 января 2027 года. "
    "Субсидии предоставляются юридическим лицам и индивидуальным "
    "предпринимателям Калининградской области. "
    "Контроль исполнения возложен на Министерство финансов."
)


def make_answerer() -> ExtractiveDocumentAnswerer:
    return ExtractiveDocumentAnswerer()


def test_extractive_answer_finds_relevant_fragment() -> None:
    result = make_answerer().answer(
        title="О субсидиях",
        metadata="Постановление № 12",
        text=TEXT,
        question="Когда документ вступает в силу?",
        history=[],
    )

    assert result.method == "extractive"
    assert len(result.quotes) == 1
    assert "1 января 2027" in result.quotes[0]
    assert result.suggested_questions


def test_extractive_generic_question_returns_intro() -> None:
    result = make_answerer().answer(
        title="О субсидиях",
        metadata="",
        text=TEXT,
        question="О чём этот документ?",
        history=[],
    )

    assert result.method == "extractive"
    assert result.quotes


def test_extractive_without_text_reports_metadata() -> None:
    result = make_answerer().answer(
        title="Скан постановления",
        metadata="Постановление № 12 · 01.01.2027",
        text="",
        question="О чём документ?",
        history=[],
    )

    assert result.method == "extractive"
    assert not result.quotes
    assert "не извлечён текст" in result.answer
    assert "Постановление № 12" in result.answer


def test_extractive_without_match_is_honest() -> None:
    result = make_answerer().answer(
        title="О субсидиях",
        metadata="",
        text=TEXT,
        question="Сколько денег выделено на ремонт дорог?",
        history=[],
    )

    assert result.method == "extractive"
    assert not result.quotes
    assert "не нашлось фрагмента" in result.answer
