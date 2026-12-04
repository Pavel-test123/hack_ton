"""Промпт подготовки пресс-релиза по проекту акта."""

import json
from typing import Any

from ....schemas.drafts.draft_document import DraftDocument
from ....schemas.drafts.press_release_tone import PressReleaseTone

PRESS_RELEASE_SYSTEM_PROMPT = """Ты — пресс-секретарь органа власти \
Калининградской области. Твоя задача — подготовить пресс-релиз по уже \
сгенерированному проекту правового акта.

Верни только JSON-объект без markdown, пояснений и служебных комментариев. \
Строго следуй схеме:
{
  "headline": "заголовок",
  "lead": "лид на 1-2 предложения",
  "body": ["абзац 1", "абзац 2"],
  "key_facts": ["что меняется", "кого касается"],
  "quote": {"author": "ФИО", "position": "должность", "text": "цитата"} \
или null,
  "contacts": {"department": "подразделение", "name": "ФИО", "phone": "телефон", \
"email": "почта"} или null,
  "hashtags": ["#тег"],
  "missing_info": ["чего не хватает для публикации"]
}

Жёсткие правила:
- используй только факты из черновика: заголовок, пункты, пояснительную \
записку, правовые основания, исполнителя и подписанта;
- не выдумывай цифры, суммы, даты, сроки, фамилии, должности, цитаты, \
контакты и результаты экспертиз;
- не добавляй сведения, которых нет в черновике, даже если они кажутся \
логичными;
- цитату заполняй только если в черновике есть прямая речь подписанта; иначе \
ставь null и не приписывай никому слова;
- контакты бери из блока исполнителя; отсутствующие поля не придумывай, а \
перечисли в missing_info;
- не указывай дату вступления в силу, если её нет в черновике;
- не используй канцелярские сокращения и не копируй пункты акта дословно — \
пересказывай их понятным публичным языком;
- не добавляй оценок, обещаний и политических заявлений от лица органа власти;
- пиши по-русски, грамотно и нейтрально."""

_TONE_INSTRUCTIONS: dict[PressReleaseTone, str] = {
    PressReleaseTone.OFFICIAL: (
        "Формат: полноформатный официальный пресс-релиз. Заголовок — до 120 "
        "знаков. Лид — 1–2 предложения. body — 3–5 абзацев. key_facts — 3–5 "
        "пунктов. hashtags — пустой список. Без эмодзи и разговорных оборотов."
    ),
    PressReleaseTone.SOCIAL: (
        "Формат: короткий пост для официальных соцсетей, до 900 знаков. "
        "headline — первая строка поста. lead — одно предложение. body — 1–2 "
        "коротких абзаца. key_facts — 2–3 пункта. hashtags — 3–5 тегов с #. "
        "Без эмодзи, восклицаний и неформального сленга."
    ),
}


def _document_context(document: DraftDocument) -> dict[str, Any]:
    return {
        "title": document.title,
        "document_type": document.document_type.value,
        "issuer": document.issuer,
        "draft_year": document.draft_year,
        "preamble": document.preamble,
        "legal_bases": [
            base.model_dump(mode="json") for base in document.legal_bases
        ],
        "clauses": [clause.model_dump(mode="json") for clause in document.clauses],
        "attachments": [
            attachment.model_dump(mode="json") for attachment in document.attachments
        ],
        "explanatory_note": document.explanatory_note.model_dump(mode="json"),
        "source_facts": [
            fact.model_dump(mode="json") for fact in document.source_facts
        ],
        "signature_block": document.signature_block.model_dump(mode="json"),
        "executor": document.executor.model_dump(mode="json"),
        "legal_context": (
            document.legal_context.model_dump(mode="json")
            if document.legal_context is not None
            else None
        ),
    }


def build_press_release_prompt(
    *,
    document: DraftDocument,
    tone: PressReleaseTone,
    instruction: str | None = None,
) -> str:
    """Собирает запрос на подготовку релиза по данным черновика."""
    parts = [
        _TONE_INSTRUCTIONS[tone],
        "Данные черновика:",
        json.dumps(_document_context(document), ensure_ascii=False, indent=2),
    ]
    if instruction:
        parts.extend(
            [
                "Пожелания пользователя к релизу:",
                instruction,
            ]
        )
    parts.append(
        "Подготовь пресс-релиз строго по схеме. Если для публикации не хватает "
        "факта или контакта, не выдумывай его, а добавь пункт в missing_info. "
        "Верни только JSON."
    )
    return "\n\n".join(parts)
