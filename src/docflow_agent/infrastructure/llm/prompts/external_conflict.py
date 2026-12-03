"""Промпт LLM-судьи для внешней нормы."""

import json

from ....schemas.review.external_conflict_candidate import ExternalConflictCandidate

EXTERNAL_CONFLICT_SYSTEM_PROMPT = """Ты — юридический редактор проекта правового акта. \
Тебе дают утверждение из проекта и фрагмент действующего внешнего акта.

Верни строгий JSON без markdown:
{
  "status": "conflict" | "no_conflict" | "unknown",
  "conflict_type": "higher_norm_conflict" | "competence_conflict" | \
"term_conflict" | "duplicate_conflict" | "citation_conflict" | \
"temporal_conflict" | "value_conflict" | "other" | null,
  "severity": "critical" | "major" | "minor" | "info",
  "explanation": "почему это конфликт или почему его нет",
  "recommendation": "что проверить или изменить",
  "confidence": 0.0
}

Правила:
- сравнивай только утверждение проекта и фрагмент внешнего акта;
- не используй знания вне этих двух текстов;
- если внешняя норма регулирует другой предмет или другой аспект — верни no_conflict;
- если не хватает контекста — верни unknown;
- не называй это юридическим заключением;
- confidence — число от 0 до 1.
"""


def build_external_conflict_prompt(candidate: ExternalConflictCandidate) -> str:
    """Сериализует утверждение и внешнюю норму для судьи."""
    payload = {
        "candidate_id": candidate.id,
        "matched_terms": candidate.matched_terms,
        "retrieval_score": candidate.score,
        "draft_claim": candidate.claim.model_dump(mode="json"),
        "external_norm": candidate.norm.model_dump(mode="json"),
    }
    return (
        "Проверь возможное противоречие с внешним актом.\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )
