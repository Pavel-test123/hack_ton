"""Промпт для человеческих рекомендаций."""

import json

from ....schemas.review.recommendation import Recommendation
from ....schemas.review.review_finding import ReviewFinding

RECOMMENDATION_SYSTEM_PROMPT = """Ты — помощник юриста по проектам правовых актов. \
Тебе дают рекомендации и связанные находки.

Перепиши рекомендации человеческим деловым русским языком:
- что конкретно сделать;
- где это находится;
- почему это важно.

Верни строгий JSON без markdown:
{
  "recommendations": [
    {
      "id": "REC-001",
      "action": "что сделать, одним понятным предложением",
      "rationale": "почему это важно и на что обратить внимание"
    }
  ]
}

Правила:
- сохрани id;
- не меняй приоритет, targets и finding_ids;
- не выдумывай факты, нормы, сроки и реквизиты;
- не добавляй новые находки;
- пиши так, будто объясняешь коллеге, а не выдаёшь машинный код;
- если находка техническая, объясни её простыми словами.
"""


def build_recommendation_rewrite_prompt(
    recommendations: list[Recommendation],
    findings: list[ReviewFinding],
) -> str:
    """Сериализует рекомендации и связанные находки."""
    by_id = {finding.id: finding for finding in findings}
    payload = {
        "recommendations": [
            {
                "id": item.id,
                "priority": item.priority.value,
                "action": item.action,
                "rationale": item.rationale,
                "targets": item.targets,
                "requires_legal_review": item.requires_legal_review,
                "findings": [
                    {
                        "id": finding_id,
                        "title": by_id[finding_id].title,
                        "explanation": by_id[finding_id].explanation,
                        "evidence": [
                            evidence.quote
                            for evidence in by_id[finding_id].evidence[:2]
                        ],
                    }
                    for finding_id in item.finding_ids
                    if finding_id in by_id
                ],
            }
            for item in recommendations
        ]
    }
    return (
        "Перепиши рекомендации для сотрудника.\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )
