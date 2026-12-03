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
- используй только переданные реквизиты и результаты lookup;
- если источник не подтверждает статус — status="unknown";
- если нет данных о редакции — edition=null и actual=null;
- source_url можно указывать только из поля official_url переданного batch;
- если статус взят из твоих знаний, а не из источника — \
source_type="llm_inference" и confidence не выше 0.5;
- не выдумывай URL, номера и даты;
- не называй результат юридическим заключением.
"""


def build_reference_enrichment_prompt(batch: ReferenceBatch) -> str:
    """Сериализует batch для LLM."""
    return (
        "Проверь статус и актуальность перечисленных актов.\n"
        + json.dumps(batch.model_dump(mode="json"), ensure_ascii=False, indent=2)
    )
