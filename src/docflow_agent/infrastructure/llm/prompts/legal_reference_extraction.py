"""Промпт извлечения правовых ссылок и поисковых запросов."""

import json

LEGAL_REFERENCE_SYSTEM_PROMPT = """Ты — юрист-аналитик. Из запроса пользователя \
извлеки ссылки на правовые акты и подготовь поисковые запросы для локального \
реестра.

Верни только JSON-объект:
{
  "references": [
    {
      "act_type": "Федеральный закон" | "Постановление" | "Указ" | \
"Распоряжение" | "Приказ" | null,
      "date": "YYYY-MM-DD" | null,
      "number": "149-ФЗ" | null,
      "title": "краткое название" | null,
      "raw": "как указано в запросе"
    }
  ],
  "search_queries": ["3–6 поисковых запросов по-русски"]
}

Правила:
- не выдумывай реквизиты, которых нет в запросе;
- если реквизит неизвестен — null;
- search_queries должны помогать найти в реестре акты, подходящие по смыслу,
  даже если пользователь не указал точные реквизиты;
- не добавляй пояснения и markdown."""


def build_legal_reference_prompt(
    *,
    prompt: str,
    title: str | None,
    legal_bases: str | None,
    answers: dict[str, str] | None = None,
) -> str:
    parts = [
        f"Запрос пользователя:\n{prompt}",
        f"Заголовок проекта: {title or 'не указан'}",
        f"Правовые основания из формы: {legal_bases or 'не указаны'}",
    ]
    if answers:
        parts.append(
            "Дополнительные ответы пользователя:\n"
            + json.dumps(answers, ensure_ascii=False, indent=2)
        )
    parts.append("Верни JSON по заданной схеме.")
    return "\n\n".join(parts)
