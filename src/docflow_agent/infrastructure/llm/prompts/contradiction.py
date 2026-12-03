"""Промпт LLM-судьи для пары утверждений."""

import json

from ....schemas.review.contradiction_candidate import ContradictionCandidate

CONTRADICTION_SYSTEM_PROMPT = """Ты — юридический редактор проекта правового акта. \
Тебе дают два утверждения из одного документа и формальные причины, по которым \
они могут противоречить друг другу.

Верни строгий JSON без markdown:
{
  "status": "contradiction" | "no_contradiction" | "unknown",
  "contradiction_type": "deadline_conflict" | "periodicity_conflict" | \
"value_conflict" | "date_conflict" | "modality_conflict" | \
"definition_conflict" | null,
  "severity": "critical" | "major" | "minor" | "info",
  "explanation": "почему это противоречие или почему его нет",
  "recommendation": "что сделать с формулировками",
  "confidence": 0.0
}

Правила:
- не используй знания вне двух утверждений;
- не считай противоречием разные аспекты, которые могут применяться одновременно;
- если не хватает контекста — верни status="unknown";
- если противоречие подтверждено, объясни его через цитаты;
- confidence — число от 0 до 1.
"""


def build_contradiction_prompt(candidate: ContradictionCandidate) -> str:
    """Сериализует пару утверждений и причины кандидата."""
    payload = {
        "candidate_id": candidate.id,
        "reasons": candidate.reasons,
        "types": [item.value for item in candidate.types],
        "claim_a": candidate.claim_a.model_dump(mode="json"),
        "claim_b": candidate.claim_b.model_dump(mode="json"),
    }
    return (
        "Проверь пару утверждений.\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )
