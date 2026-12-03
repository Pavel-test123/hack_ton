from docflow_agent.domain.analysis.text_summarizer import TextSummarizer


def test_summary_keeps_most_relevant_sentences() -> None:
    text = (
        "Правительство Калининградской области утвердило бюджет на следующий год. "
        "Бюджет предусматривает увеличение расходов на здравоохранение и образование. "
        "Дополнительные средства выделены на строительство жилья и дорог. "
        "В остальном документ носит технический характер."
    )

    summary = TextSummarizer(max_sentences=2, max_chars=400).summarize(text)

    assert "бюджет" in summary.lower()
    assert summary.count(".") <= 2
    assert len(summary) <= 400


def test_empty_text_falls_back_to_title() -> None:
    summary = TextSummarizer().summarize("", title="Постановление о бюджете")

    assert summary == "Постановление о бюджете"


def test_summary_is_truncated_to_limit() -> None:
    text = "Очень длинное предложение " * 50 + "."
    summary = TextSummarizer(max_sentences=1, max_chars=200).summarize(text)

    assert len(summary) <= 200
    assert summary.endswith("…")
