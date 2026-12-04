from uuid import uuid4

import pytest
from pydantic import ValidationError

from docflow_agent.schemas.drafts.draft_create_request import DraftCreateRequest
from docflow_agent.schemas.drafts.draft_type import DraftType


def test_request_accepts_all_three_parts() -> None:
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble="В целях обеспечения безопасности граждан",
        body="1. Установить требования к выгулу домашних собак.",
        conclusion="Контроль возложить на заместителя Председателя Правительства.",
    )

    assert request.preamble
    assert request.body
    assert request.conclusion


def test_request_requires_all_three_parts() -> None:
    with pytest.raises(ValidationError):
        DraftCreateRequest(
            document_type=DraftType.GOVERNMENT_RESOLUTION,
            preamble="В целях обеспечения безопасности граждан",
            body="",
            conclusion="Контроль возложить на заместителя Председателя.",
        )


def test_request_accepts_basis_document_ids() -> None:
    first = uuid4()
    second = uuid4()

    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble="В целях обеспечения безопасности граждан",
        body="1. Установить требования к выгулу домашних собак.",
        conclusion="Контроль возложить на заместителя Председателя Правительства.",
        basis_document_ids=[first, second],
    )

    assert request.basis_document_ids == [first, second]


def test_removed_form_fields_are_not_part_of_request() -> None:
    fields = DraftCreateRequest.model_fields

    assert "prompt" not in fields
    assert "structured" not in fields
    assert "validity_term" not in fields
    assert "legal_bases" not in fields
    assert "extra_requirements" not in fields
