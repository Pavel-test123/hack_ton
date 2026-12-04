from docflow_agent.infrastructure.drafts.subtype_catalog import DraftSubtypeCatalog
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.infrastructure.llm.prompts.draft_generation import (
    build_draft_generation_prompt,
)
from docflow_agent.schemas.drafts.draft_create_request import DraftCreateRequest
from docflow_agent.schemas.drafts.draft_type import DraftType


def test_generation_prompt_includes_subtype_context() -> None:
    subtype = DraftSubtypeCatalog().get(
        DraftType.GOVERNMENT_RESOLUTION,
        "subsidy",
    )
    base = DraftTemplateCatalog().get_template(DraftType.GOVERNMENT_RESOLUTION)
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        subtype="subsidy",
        preamble="В соответствии с Бюджетным кодексом Российской Федерации.",
        body="1. Утвердить порядок предоставления субсидии.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
    )

    prompt = build_draft_generation_prompt(
        profile=DraftTemplateCatalog().get_profile(
            DraftType.GOVERNMENT_RESOLUTION
        ),
        template=subtype.merge_into(base),
        request=request,
        subtype=subtype,
    )

    assert "Подтип документа (контекст, а не жёсткая подстановка)" in prompt
    assert "Предоставление субсидии или гранта" in prompt
    assert "generation_rules" in prompt
    assert '"subtype": "subsidy"' in prompt


def test_generation_prompt_marks_absent_subtype() -> None:
    base = DraftTemplateCatalog().get_template(DraftType.GOVERNMENT_ORDER)
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_ORDER,
        preamble="В целях организации работы межведомственной группы.",
        body="1. Создать рабочую группу по вопросам реализации проекта.",
        conclusion="Настоящее распоряжение вступает в силу со дня подписания.",
    )

    prompt = build_draft_generation_prompt(
        profile=DraftTemplateCatalog().get_profile(DraftType.GOVERNMENT_ORDER),
        template=base,
        request=request,
    )

    assert "Подтип не выбран" in prompt
