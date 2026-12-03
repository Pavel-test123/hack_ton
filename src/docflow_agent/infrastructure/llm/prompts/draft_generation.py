"""Промпты генерации и доработки проектов актов."""

import json
from typing import Any

from ....schemas.drafts.draft_create_request import DraftCreateRequest
from ....schemas.drafts.draft_profile import DraftProfile

DRAFT_SYSTEM_PROMPT = """Ты — помощник по подготовке проектов правовых актов \
Калининградской области. Твоя задача — заполнить строгий JSON-шаблон по ответам \
пользователя.

Верни только JSON-объект без markdown и пояснений. Обязательные правила:
- stage всегда "draft";
- document_type и issuer бери из профиля, не меняй их;
- place всегда "Калининград";
- document_date и registration_number всегда null;
- draft_year — год проекта;
- title — краткий заголовок о предмете регулирования, без точки в конце;
- clauses — последовательная арабская нумерация; подпункты — вида 1.1;
- не добавляй пустые пункты: у каждого пункта должен быть текст или подпункты;
- не выдумывай номера и даты актов-оснований, суммы, ФИО, сроки, полномочия, \
подписи, результаты экспертиз и регистрационный номер;
- не включай в preamble формулу «постановляет:»/«постановляю:» — она \
добавляется автоматически при вёрстке;
- если значение неизвестно — оставь null и добавь вопрос в missing_fields;
- каждый существенный факт, взятый из ответа пользователя, отражай в source_facts;
- если добавляешь приложение, заполни его title и text; не создавай пустые приложения;
- review_flags всегда содержит unresolved LEGAL_REVIEW_REQUIRED;
- если обязательное поле не заполнено, добавь его в missing_fields с JSON Pointer;
- не добавляй срок исполнения и пункт контроля в каждый акт без необходимости;
- пиши по-русски, официальным деловым стилем."""


def build_draft_generation_prompt(
    *,
    profile: DraftProfile,
    template: dict[str, Any],
    request: DraftCreateRequest,
    answers: dict[str, str] | None = None,
) -> str:
    """Собирает запрос на первую генерацию JSON."""
    parts = [
        "Профиль акта:",
        json.dumps(profile.model_dump(mode="json"), ensure_ascii=False, indent=2),
        "Шаблон JSON, который нужно заполнить:",
        json.dumps(template, ensure_ascii=False, indent=2),
        "Ответы пользователя:",
        request.model_dump_json(exclude_none=True, indent=2),
    ]
    if answers:
        parts.extend(
            [
                "Дополнительные ответы на вопросы:",
                json.dumps(answers, ensure_ascii=False, indent=2),
            ]
        )
    parts.append(
        "Заполни шаблон. Незаполненные обязательные поля оставь null и перечисли "
        "в missing_fields. Верни полный JSON."
    )
    return "\n\n".join(parts)


def build_draft_revision_prompt(
    *,
    profile: DraftProfile,
    template: dict[str, Any],
    current_payload: dict[str, Any],
    instruction: str,
    answers: dict[str, str] | None = None,
) -> str:
    """Собирает запрос на доработку существующего JSON."""
    parts = [
        "Профиль акта:",
        json.dumps(profile.model_dump(mode="json"), ensure_ascii=False, indent=2),
        "Шаблон JSON:",
        json.dumps(template, ensure_ascii=False, indent=2),
        "Текущий проект:",
        json.dumps(current_payload, ensure_ascii=False, indent=2),
        f"Что нужно изменить: {instruction}",
    ]
    if answers:
        parts.extend(
            [
                "Ответы пользователя на вопросы:",
                json.dumps(answers, ensure_ascii=False, indent=2),
            ]
        )
    parts.append(
        "Верни полностью обновлённый JSON по той же схеме. Не выдумывай факты, "
        "которых нет в текущем проекте или ответах пользователя. Сохрани "
        "stage=draft, document_date=null и registration_number=null."
    )
    return "\n\n".join(parts)
