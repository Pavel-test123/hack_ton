from docflow_agent.domain.drafts.preamble_normalizer import PreambleNormalizer


def test_clean_preamble_is_preserved() -> None:
    text = "В соответствии со статьей 18 Уставного закона области:"

    assert PreambleNormalizer().normalize(text) == text


def test_establishing_formula_is_removed() -> None:
    text = (
        "В соответствии с Бюджетным кодексом Российской Федерации "
        "Правительство Калининградской области устанавливает следующее."
    )

    assert PreambleNormalizer().normalize(text) == (
        "В соответствии с Бюджетным кодексом Российской Федерации."
    )


def test_formula_only_preamble_becomes_empty() -> None:
    text = "Правительство Калининградской области устанавливает следующее."

    assert PreambleNormalizer().normalize(text) is None


def test_postanovlyaet_formula_is_removed() -> None:
    text = (
        "В соответствии с Бюджетным кодексом Российской Федерации "
        "Правительство Калининградской области постановляет:"
    )

    assert PreambleNormalizer().normalize(text) == (
        "В соответствии с Бюджетным кодексом Российской Федерации."
    )


def test_postanovlyayu_formula_is_removed() -> None:
    text = "В соответствии со статьей 7 Уставного закона области постановляю:"

    assert PreambleNormalizer().normalize(text) == (
        "В соответствии со статьей 7 Уставного закона области."
    )


def test_spaced_formula_is_removed() -> None:
    text = "В соответствии с законом п о с т а н о в л я е т:"

    assert PreambleNormalizer().normalize(text) == (
        "В соответствии с законом."
    )


def test_has_operative_formula() -> None:
    normalizer = PreambleNormalizer()

    assert normalizer.has_operative_formula(
        "Правительство Калининградской области постановляет:"
    )
    assert normalizer.has_operative_formula(
        "Правительство Калининградской области устанавливает следующее."
    )
    assert not normalizer.has_operative_formula(
        "В соответствии с Бюджетным кодексом Российской Федерации."
    )
