from docflow_agent.domain.drafts.request_sanitizer import DraftRequestSanitizer
from docflow_agent.schemas.drafts.draft_create_request import DraftCreateRequest
from docflow_agent.schemas.drafts.draft_type import DraftType


def _request(**overrides) -> DraftCreateRequest:
    payload = {
        "document_type": DraftType.GOVERNMENT_RESOLUTION,
        "preamble": "В целях поддержки семей с детьми.",
        "body": "1. Утвердить порядок предоставления мер поддержки семьям.",
        "conclusion": "Настоящее постановление вступает в силу со дня опубликования.",
    }
    payload.update(overrides)
    return DraftCreateRequest(**payload)


def test_sanitizer_drops_placeholder_fields() -> None:
    request = _request(
        title="1",
        deadline="тест",
        executor_name="хз",
        executor_phone="не знаю",
        executor_department="asdf",
        signer_position="1",
        signer_name="придумай сам",
        example_text="qwerty",
    )

    cleaned = DraftRequestSanitizer().sanitize(request)

    assert cleaned.preamble == request.preamble
    assert cleaned.body == request.body
    assert cleaned.conclusion == request.conclusion
    assert cleaned.title is None
    assert cleaned.deadline is None
    assert cleaned.executor_name is None
    assert cleaned.executor_phone is None
    assert cleaned.executor_department is None
    assert cleaned.signer_position is None
    assert cleaned.signer_name is None
    assert cleaned.example_text is None


def test_sanitizer_keeps_meaningful_fields() -> None:
    request = _request(
        title="О мерах поддержки семей",
        executor_name="Иванов Иван Иванович",
        executor_phone="+7 (4012) 00-00-00",
    )

    cleaned = DraftRequestSanitizer().sanitize(request)

    assert cleaned.title == "О мерах поддержки семей"
    assert cleaned.executor_name == "Иванов Иван Иванович"
    assert cleaned.executor_phone == "+7 (4012) 00-00-00"


def test_sanitizer_drops_placeholder_answers() -> None:
    answers = {
        "/title": "1",
        "/clauses": "Утвердить порядок предоставления субсидий.",
        "/legal_bases": "придумай сам",
    }

    cleaned = DraftRequestSanitizer().sanitize_answers(answers)

    assert cleaned == {
        "/clauses": "Утвердить порядок предоставления субсидий.",
    }


def test_sanitizer_returns_none_when_all_answers_are_placeholders() -> None:
    cleaned = DraftRequestSanitizer().sanitize_answers(
        {"/title": "1", "/legal_bases": "хз"}
    )

    assert cleaned is None
