import pytest
from pydantic import ValidationError

from docflow_agent.schemas.drafts.draft_create_request import DraftCreateRequest
from docflow_agent.schemas.drafts.draft_type import DraftType


def test_structured_request_accepts_all_three_parts() -> None:
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        prompt="О регулировании выгула домашних собак",
        structured=True,
        preamble="В целях обеспечения безопасности граждан",
        body="1. Установить требования к выгулу домашних собак.",
        conclusion="Контроль возложить на заместителя Председателя Правительства.",
        validity_term="до 31.12.2027",
    )

    assert request.structured is True
    assert request.preamble
    assert request.body
    assert request.conclusion
    assert request.validity_term == "до 31.12.2027"


def test_structured_request_requires_all_three_parts() -> None:
    with pytest.raises(ValidationError):
        DraftCreateRequest(
            document_type=DraftType.GOVERNMENT_RESOLUTION,
            prompt="О регулировании выгула домашних собак",
            structured=True,
            preamble="В целях обеспечения безопасности граждан",
            body="",
            conclusion="Контроль возложить на заместителя Председателя.",
        )


def test_legacy_request_still_works_without_structured_parts() -> None:
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        prompt="Подготовить постановление о мерах поддержки семей.",
    )

    assert request.structured is False
    assert request.preamble is None
