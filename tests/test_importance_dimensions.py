from docflow_agent.domain.analysis.importance_dimensions import ImportanceDimensions
from docflow_agent.domain.analysis.importance_level import ImportanceLevel


def test_dimensions_total_and_reason() -> None:
    dimensions = ImportanceDimensions(
        legal_force=20,
        impact_scope=15,
        subject_significance=15,
        consequences=10,
        urgency=5,
        novelty=6,
        obligations=5,
    )

    assert dimensions.total() == 76
    assert "legal_force=20/20" in dimensions.as_reason()
    assert "obligations=5/5" in dimensions.as_reason()


def test_level_from_score() -> None:
    assert ImportanceLevel.from_score(90) is ImportanceLevel.CRITICAL
    assert ImportanceLevel.from_score(85) is ImportanceLevel.CRITICAL
    assert ImportanceLevel.from_score(84) is ImportanceLevel.IMPORTANT
    assert ImportanceLevel.from_score(55) is ImportanceLevel.IMPORTANT
    assert ImportanceLevel.from_score(54) is ImportanceLevel.INFORMATIONAL
