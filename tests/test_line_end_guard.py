from docflow_agent.domain.drafts.line_end_guard import (
    NO_BREAK_SPACE,
    LineEndGuard,
)


def test_protects_space_after_preposition() -> None:
    result = LineEndGuard().protect("В соответствии с законом")

    assert result == (
        f"В{NO_BREAK_SPACE}соответствии "
        f"с{NO_BREAK_SPACE}законом"
    )


def test_protects_conjunctions_and_particles() -> None:
    result = LineEndGuard().protect(
        "организации и проведении, а также не"
    )

    assert "и\u00a0проведении" in result
    assert "а\u00a0также" in result


def test_protects_space_after_dash() -> None:
    result = LineEndGuard().protect("Срок — 2026")

    assert result == f"Срок —{NO_BREAK_SPACE}2026"


def test_removes_trailing_dash() -> None:
    assert LineEndGuard().protect("Срок —") == "Срок"


def test_detects_forbidden_endings() -> None:
    guard = LineEndGuard()

    assert guard.has_forbidden_ending("текст в")
    assert guard.has_forbidden_ending("текст и")
    assert guard.has_forbidden_ending("текст не")
    assert guard.has_forbidden_ending("текст —")
    assert not guard.has_forbidden_ending("____________ / И.И.")
    assert not guard.has_forbidden_ending("А.С.")
    assert not guard.has_forbidden_ending("текст в порядке.")
    assert not guard.has_forbidden_ending("текст — продолжение.")


def test_returns_forbidden_lines() -> None:
    lines = [
        "Первая строка в",
        "Вторая строка —",
        "Третья строка в порядке.",
    ]

    assert LineEndGuard().forbidden_lines(lines) == lines[:2]
