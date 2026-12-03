"""Детерминированная оценка важности документа.

Модель отвечает за тип и сводки, а score считается по понятным весам:
одинаковый документ всегда получает одинаковый score.
"""

import re

from .importance_assessment import ImportanceAssessment
from .importance_level import ImportanceLevel
from .importance_type import ImportanceType

CRITICAL_THRESHOLD = 85
IMPORTANT_THRESHOLD = 50

_AMOUNT_RE = re.compile(r"\d[\d\s.,]*(?:млн|млрд|тыс|руб)", re.IGNORECASE)


class ImportanceClassifier:
    """Считает важность по типу, органу, теме, масштабу и признакам акта."""

    _TYPE_WEIGHTS: tuple[tuple[tuple[str, ...], int], ...] = (
        (("федеральный конституционный закон", "федеральный закон"), 95),
        (("закон",), 90),
        (("устав",), 90),
        (("указ",), 86),
        (("постановление",), 70),
        (("положение", "регламент", "правила", "порядок"), 68),
        (("распоряжение",), 60),
        (("приказ",), 54),
        (("письмо", "уведомление", "сообщение"), 28),
    )

    _AUTHORITY_BONUSES: tuple[tuple[str, int], ...] = (
        ("президент", 12),
        ("правительство российской федерации", 10),
        ("губернатор", 10),
        ("правительство калининградской области", 6),
        ("министерство", 4),
        ("служба", 3),
        ("агентство", 3),
        ("администрация", 2),
        ("муниципальн", 1),
    )

    _TOPIC_WEIGHTS: tuple[tuple[tuple[str, ...], int, ImportanceType], ...] = (
        (
            ("безопасн", "чрезвычан", "оборон", "терроризм", "коррупц", "пожарн"),
            15,
            ImportanceType.STRATEGIC,
        ),
        (
            ("бюджет", "налог", "тариф", "субсиди", "финанс", "доход", "расход", "цен"),
            12,
            ImportanceType.FINANCIAL,
        ),
        (
            ("социал", "льгот", "выплат", "поддержк", "семь", "дет", "пенсион"),
            10,
            ImportanceType.SOCIAL,
        ),
        (
            ("здравоохран", "образован", "культур", "спорт"),
            6,
            ImportanceType.SOCIAL,
        ),
        (
            (
                "строит",
                "жкх",
                "дорог",
                "транспорт",
                "инфраструктур",
                "земл",
                "градостроит",
            ),
            7,
            ImportanceType.OPERATIONAL,
        ),
        (
            ("кадр", "служб", "назначен", "увольнен", "аттестац"),
            6,
            ImportanceType.PERSONNEL,
        ),
        (
            ("информац", "новост", "разъясн", "сообщен", "пресс"),
            -12,
            ImportanceType.INFORMATIONAL,
        ),
        (("отчет", "доклад", "анализ"), -8, ImportanceType.INFORMATIONAL),
    )

    _CRITICAL_TYPES = ("закон", "указ", "устав", "конституц")
    _CRITICAL_TOPICS = ("бюджет", "безопасн", "чрезвычан", "оборон", "налог")

    def classify(
        self,
        *,
        title: str,
        text: str | None = None,
        doc_type: str | None = None,
        authority: str | None = None,
        region: str | None = None,
    ) -> ImportanceAssessment:
        """Возвращает уровень, score, тип и объяснение."""
        title_context = " ".join(
            part for part in (doc_type, title, authority, region) if part
        ).lower()
        analysis_context = f"{title_context} {(text or '')[:20000].lower()}".strip()
        factors: list[str] = []

        base, type_label = self._base_score(title_context)
        score = base
        factors.append(f"база: {type_label} {base:+d}")

        authority_bonus, authority_label = self._bonus(title_context, self._AUTHORITY_BONUSES)
        if authority_bonus:
            score += authority_bonus
            factors.append(f"орган: {authority_label} {authority_bonus:+d}")

        topic_bonus, topic_penalty, importance_type, topic_hits = self._topic_score(
            analysis_context
        )
        if topic_bonus:
            score += topic_bonus
            factors.append(f"тема: {', '.join(topic_hits)} +{topic_bonus}")
        if topic_penalty:
            score += topic_penalty
            factors.append(f"тема: {topic_penalty:+d}")
        if importance_type is ImportanceType.OTHER:
            importance_type = self._type_from_doc_type(title_context)

        scope_bonus = self._scope_score(analysis_context)
        if scope_bonus:
            score += scope_bonus
            factors.append(f"масштаб: {scope_bonus:+d}")

        change_bonus = self._change_score(title_context)
        if change_bonus:
            score += change_bonus
            factors.append(f"характер акта: {change_bonus:+d}")

        if _AMOUNT_RE.search(text or ""):
            score += 4
            factors.append("есть суммы/ставки: +4")

        if any(
            term in analysis_context
            for term in ("кодекс", "федеральный закон", "указ президента")
        ):
            score += 2
            factors.append("ссылки на правовые акты: +2")

        if any(term in analysis_context for term in ("в срок до", "не позднее", "немедленно")):
            score += 2
            factors.append("срочность: +2")

        score = max(0, min(100, score))
        critical_allowed = self._critical_allowed(title_context)
        cap = 100 if critical_allowed else self._type_cap(title_context)
        if score > cap:
            score = cap
            factors.append(f"потолок типа: {cap}")

        level = self._level_for_score(score)
        factors.append(f"итог: {score}")
        return ImportanceAssessment(
            level=level,
            score=score,
            importance_type=importance_type,
            reason="; ".join(factors),
        )

    def _base_score(self, context: str) -> tuple[int, str]:
        for terms, weight in self._TYPE_WEIGHTS:
            if any(term in context for term in terms):
                return weight, terms[0]
        return 45, "тип не определён"

    def _bonus(self, context: str, rules: tuple[tuple[str, int], ...]) -> tuple[int, str]:
        for label, weight in rules:
            if label in context:
                return weight, label
        return 0, ""

    def _topic_score(
        self,
        context: str,
    ) -> tuple[int, int, ImportanceType, list[str]]:
        positive = 0
        negative = 0
        best_type = ImportanceType.OTHER
        best_weight = 0
        hits: list[str] = []
        for terms, weight, importance_type in self._TOPIC_WEIGHTS:
            matched = [term for term in terms if term in context]
            if not matched:
                continue
            if weight > 0:
                positive += weight
                hits.extend(matched[:2])
                if weight > best_weight:
                    best_weight = weight
                    best_type = importance_type
            else:
                negative += weight
        return min(positive, 24), max(negative, -20), best_type, hits

    def _type_from_doc_type(self, context: str) -> ImportanceType:
        if any(term in context for term in ("положен", "регламент", "порядок", "правила")):
            return ImportanceType.NORMATIVE
        if any(term in context for term in ("приказ", "постановление", "распоряжение")):
            return ImportanceType.NORMATIVE
        if any(term in context for term in ("письмо", "сообщение", "уведомление")):
            return ImportanceType.INFORMATIONAL
        return ImportanceType.OTHER

    def _scope_score(self, context: str) -> int:
        score = 0
        if "федеральн" in context or "российской федерации" in context:
            score += 4
        elif "калининградск" in context:
            score += 2
        if any(term in context for term in ("муниципальн", "городск", "округ")):
            score -= 2
        if any(term in context for term in ("конкретн", "отдельн", "земельн", "кадастров")):
            score -= 5
        if any(term in context for term in ("всех", "граждан", "организац")):
            score += 2
        return score

    def _change_score(self, context: str) -> int:
        score = 0
        if "внесени изменени" in context or "изменени в" in context:
            score -= 4
        if "утверждени" in context:
            score += 3
        if "отмен" in context:
            score += 3
        if "бюджет" in context:
            score += 5
        return score

    def _critical_allowed(self, context: str) -> bool:
        if any(term in context for term in self._CRITICAL_TYPES):
            return True
        return any(term in context for term in self._CRITICAL_TOPICS)

    def _type_cap(self, context: str) -> int:
        """Потолок score по иерархии видов актов."""
        if "распоряжение" in context:
            return 74
        if "приказ" in context:
            return 79
        if "постановление" in context:
            return 84
        return 84

    def _level_for_score(self, score: int) -> ImportanceLevel:
        if score >= CRITICAL_THRESHOLD:
            return ImportanceLevel.CRITICAL
        if score >= IMPORTANT_THRESHOLD:
            return ImportanceLevel.IMPORTANT
        return ImportanceLevel.INFORMATIONAL
