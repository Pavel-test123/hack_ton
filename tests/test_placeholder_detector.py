import pytest

from docflow_agent.domain.drafts.placeholder_detector import PlaceholderDetector

_DETECTOR = PlaceholderDetector()


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "1",
        "123",
        "придумай сам",
        "Придумайте сами",
        "не знаю",
        "хз",
        "хзхз",
        "тест",
        "test",
        "asdf",
        "qwerty",
        "!!!",
        "ааааа",
        "а б в",
    ],
)
def test_placeholder_values_are_detected(value: str | None) -> None:
    assert _DETECTOR.is_placeholder(value) is True


@pytest.mark.parametrize(
    "value",
    [
        "О мерах поддержки семей",
        "Бюджетный кодекс Российской Федерации",
        "Иванов Иван Иванович",
        "Утвердить порядок предоставления субсидий",
    ],
)
def test_meaningful_values_are_not_placeholders(value: str) -> None:
    assert _DETECTOR.is_placeholder(value) is False


def test_title_requires_subject_form() -> None:
    assert _DETECTOR.is_meaningful_title("О мерах поддержки семей") is True
    assert _DETECTOR.is_meaningful_title("Об утверждении порядка") is True
    assert _DETECTOR.is_meaningful_title("Сватики Все") is False
    assert _DETECTOR.is_meaningful_title("1") is False


def test_phone_requires_digits() -> None:
    assert _DETECTOR.is_meaningful_phone("+7 (4012) 00-00-00") is True
    assert _DETECTOR.is_meaningful_phone("+7 4012") is True
    assert _DETECTOR.is_meaningful_phone("1") is False
    assert _DETECTOR.is_meaningful_phone("не знаю") is False


def test_reference_numbers_are_not_placeholders() -> None:
    assert _DETECTOR.is_placeholder("219") is False
    assert _DETECTOR.is_placeholder("3593-р") is False
    assert _DETECTOR.is_placeholder("149-ФЗ") is False
    assert _DETECTOR.is_placeholder("123") is True
    assert _DETECTOR.is_placeholder("1") is True
