"""Промпт генерации правок по отчёту."""

import json

from ....schemas.review.finding_severity import FindingSeverity
from ....schemas.review.review_report import ReviewReport

FIX_SYSTEM_PROMPT = """Ты — редактор проекта правового акта. \
Тебе дают отчёт проверки: находки, рекомендации и цитаты.

Предложи конкретные правки. Верни строгий JSON без markdown:
{
  "summary": "кратко, что предлагается исправить",
  "items": [
    {
      "finding_id": "F-001",
      "recommendation_id": "REC-001",
      "title": "короткое название правки",
      "target": "/clauses/0",
      "original": "точная цитата из документа",
      "suggested": "исправленный вариант текста",
      "explanation": "почему так лучше",
      "requires_legal_review": false
    }
  ]
}

Правила:
- не выдумывай факты, нормы, сроки, суммы и реквизиты;
- original должна быть точной цитатой из переданных evidence;
- если правка юридически неоднозначна — suggested=null и \
requires_legal_review=true;
- не добавляй новые находки;
- пиши по-русски, деловым языком;
- не меняй сам документ, только предложи правки.
"""


def build_fix_prompt(
    report: ReviewReport,
    instruction: str | None = None,
) -> str:
    """Сериализует находки и рекомендации для LLM."""
    findings = [
        {
            "id": finding.id,
            "category": finding.category.value,
            "type": finding.type,
            "severity": finding.severity.value,
            "title": finding.title,
            "explanation": finding.explanation,
            "requires_legal_review": finding.requires_legal_review,
            "evidence": [
                {
                    "quote": evidence.quote,
                    "path": evidence.path,
                    "page_from": evidence.page_from,
                }
                for evidence in finding.evidence
            ],
        }
        for finding in report.findings
        if finding.severity is not FindingSeverity.INFO
    ]
    payload = {
        "review_id": str(report.review_id),
        "document": {
            "type": report.document.document_type.value
            if report.document.document_type
            else None,
            "title": report.document.metadata.title,
        },
        "instruction": instruction,
        "findings": findings,
        "recommendations": [
            {
                "id": item.id,
                "finding_ids": item.finding_ids,
                "priority": item.priority.value,
                "action": item.action,
                "rationale": item.rationale,
                "targets": item.targets,
            }
            for item in report.recommendations
        ],
    }
    return (
        "Предложи конкретные правки по отчёту.\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )
