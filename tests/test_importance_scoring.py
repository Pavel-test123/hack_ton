from docflow_agent.domain.analysis.importance_classifier import ImportanceClassifier
from docflow_agent.domain.analysis.importance_level import ImportanceLevel
from docflow_agent.domain.analysis.importance_type import ImportanceType


def test_scoring_is_deterministic() -> None:
    classifier = ImportanceClassifier()
    params = {
        "title": "Об установлении тарифов на электрическую энергию на 2027 год",
        "doc_type": "Приказ",
        "authority": "Служба по государственному регулированию цен и тарифов",
        "region": "Калининградская область",
        "text": "Ставка составляет 6867,36 руб. за кВт·мес.",
    }

    first = classifier.classify(**params)
    second = classifier.classify(**params)

    assert first == second
    assert "база:" in first.reason
    assert "итог:" in first.reason


def test_tariff_order_is_important_financial_not_critical() -> None:
    result = ImportanceClassifier().classify(
        title="Об установлении цен (тарифов) на электрическую энергию на 2027 год",
        doc_type="Приказ",
        authority="Служба по государственному регулированию цен и тарифов",
        region="Калининградская область",
        text="Тариф составляет 6867,36209 руб./кВт·мес и 0,18941 руб./кВт·ч.",
    )

    assert result.level is ImportanceLevel.IMPORTANT
    assert result.importance_type is ImportanceType.FINANCIAL
    assert 65 <= result.score < 85


def test_federal_budget_law_is_critical() -> None:
    result = ImportanceClassifier().classify(
        title="О федеральном бюджете на 2027 год",
        doc_type="Федеральный закон",
        authority="Государственная Дума",
        region="Российская Федерация",
        text="Утверждены доходы и расходы федерального бюджета.",
    )

    assert result.level is ImportanceLevel.CRITICAL
    assert result.score >= 85
    assert "бюджет" in result.reason


def test_local_land_order_is_lower_than_regional_normative_act() -> None:
    classifier = ImportanceClassifier()
    local = classifier.classify(
        title=(
            "О подготовке проекта изменений в правила землепользования и застройки "
            "Озерского муниципального округа"
        ),
        doc_type="Приказ",
        authority="Министерство градостроительной политики Калининградской области",
        region="Калининградская область",
        text="Изменяются границы населённого пункта и земельных участков.",
    )
    regional = classifier.classify(
        title="Об утверждении порядка предоставления мер социальной поддержки",
        doc_type="Постановление",
        authority="Правительство Калининградской области",
        region="Калининградская область",
        text="Меры предоставляются гражданам и организациям региона.",
    )

    assert local.score < regional.score
    assert local.level is ImportanceLevel.IMPORTANT
