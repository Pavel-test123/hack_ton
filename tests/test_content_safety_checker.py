from docflow_agent.domain.drafts.content_safety_checker import (
    ContentSafetyChecker,
)
from docflow_agent.schemas.drafts.draft_create_request import DraftCreateRequest
from docflow_agent.schemas.drafts.draft_type import DraftType


def test_flags_profanity_and_violence() -> None:
    checker = ContentSafetyChecker()

    assert checker.check_text("сажать на бутылку и пиздить")
    assert checker.check_text("обсывать в тюрьмах")


def test_allows_official_legal_wording() -> None:
    checker = ContentSafetyChecker()

    assert (
        checker.check_text(
            "Установить административную ответственность и предусмотреть штраф."
        )
        == []
    )


def test_check_request_names_offending_parts() -> None:
    checker = ContentSafetyChecker()
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        prompt="О регулировании выгула домашних собак",
        structured=True,
        preamble="В целях обеспечения безопасности граждан",
        body="1. сажать на бутылку и пиздить",
        conclusion="Контроль возложить на заместителя Председателя.",
    )

    issues = checker.check_request(request)

    assert any("суть" in issue for issue in issues)
    assert any("нецензурная" in issue for issue in issues)
