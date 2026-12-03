"""Промпт batch-обогащения ссылок."""

import json

from ....schemas.review.reference_batch import ReferenceBatch

REFERENCE_ENRICHMENT_SYSTEM_PROMPT = """Ты — помощник по проверке правовых актов. \
Тебе дан batch ссылок и результаты внешнего поиска.

Верни строгий JSON без markdown:
{
  "acts": [
    {
      "id": "ACT-001",
      "status": "active" | "repealed" | "unknown",
      "actual": true | false | null,
      "edition": "редакция или null",
      "source_url": "URL из переданного batch или null",
      "source_type": "official" | "commercial" | "llm_inference" | "none",
      "confidence": 0.0,
      "notes": "чем подтверждено или почему unknown"
    }
  ]
}

Правила:
- используй переданные реквизиты и результаты lookup;
- если источник подтверждает статус — source_type="official" или "commercial";
- если lookup не нашёл акт, но ты уверенно знаешь его по номеру, дате и названию, \
можешь указать status, actual и edition по своим знаниям;
- в этом случае source_type="llm_inference", source_url=null, confidence не выше 0.7, \
notes="Предположение модели, требует проверки по официальному источнику.";
- если не уверен — status="unknown";
- если нет данных о редакции — edition=null и actual=null;
- source_url можно указывать только из поля official_url переданного batch;
- не выдумывай URL, номера и даты;
- не называй результат юридическим заключением.
"""


def build_reference_enrichment_prompt(batch: ReferenceBatch) -> str:
    """Сериализует batch для LLM."""
    return (
        "Проверь статус и актуальность перечисленных актов.\n"
        + json.dumps(batch.model_dump(mode="json"), ensure_ascii=False, indent=2)
    )
