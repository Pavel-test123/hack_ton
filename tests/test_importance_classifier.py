from docflow_agent.domain.analysis.importance_classifier import ImportanceClassifier
from docflow_agent.domain.analysis.importance_level import ImportanceLevel


def test_federal_law_with_budget_is_critical() -> None:
    result = ImportanceClassifier().classify(
        title="О федеральном бюджете на 2027 год",
        doc_type="Федеральный закон",
        authority="Президент Российской Федерации",
        region="Российская Федерация",
        text="Документ определяет расходы бюджета и налоговые льготы.",
    )

    assert result.level is ImportanceLevel.CRITICAL
    assert result.score >= 70
    assert "бюджет" in result.reason


def test_regional_government_decree_is_important() -> None:
    result = ImportanceClassifier().classify(
        title="О внесении изменений в порядок предоставления субсидий",
        doc_type="Постановление",
        authority="Правительство Калининградской области",
        region="Калининградская область",
    )

    assert result.level is ImportanceLevel.IMPORTANT
    assert 55 <= result.score < 85


def test_informational_message_is_low_importance() -> None:
    result = ImportanceClassifier().classify(
        title="Информационное сообщение о работе горячей линии",
        doc_type="Сообщение",
        authority="Министерство",
        region="Калининградская область",
    )

    assert result.level is ImportanceLevel.INFORMATIONAL
    assert result.score < 45


def test_ministry_order_is_important_without_extra_signals() -> None:
    result = ImportanceClassifier().classify(
        title="Об утверждении формы отчёта",
        doc_type="Приказ",
        authority="Министерство",
    )

    assert result.level is ImportanceLevel.IMPORTANT
