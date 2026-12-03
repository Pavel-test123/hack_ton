"""Экстрактивная сводка документа без внешних сервисов."""

import math
import re

_SENTENCE_RE = re.compile(r'(?<=[.!?…])\s+(?=[«"“(A-ZА-ЯЁ0-9])')
_WORD_RE = re.compile(r"[а-яёa-z0-9-]{4,}")
_SPACE_RE = re.compile(r"\s+")

_IMPORTANT_TERMS = frozenset(
    {
        "бюджет",
        "налог",
        "субсиди",
        "субвенц",
        "дотац",
        "льгот",
        "тариф",
        "безопасн",
        "чрезвычайн",
        "оборон",
        "социальн",
        "здравоохран",
        "образован",
        "жилищ",
        "строительств",
        "земельн",
        "инвестиц",
        "пенси",
        "труд",
        "лицензи",
        "запрет",
        "ограничен",
        "ответственн",
        "штраф",
        "финансирован",
        "госзакуп",
        "контракт",
        "экологи",
        "транспорт",
        "цифров",
        "миграц",
    }
)

_STOPWORDS = frozenset(
    {
        "этого",
        "этот",
        "этой",
        "этом",
        "также",
        "который",
        "которая",
        "которое",
        "которые",
        "которых",
        "которым",
        "которыми",
        "только",
        "после",
        "перед",
        "через",
        "между",
        "более",
        "менее",
        "может",
        "можно",
        "должен",
        "должна",
        "должно",
        "должны",
        "будет",
        "будут",
        "были",
        "было",
        "быть",
        "есть",
        "или",
        "либо",
        "при",
        "для",
        "что",
        "чтобы",
        "как",
        "так",
        "где",
        "когда",
        "если",
        "то",
        "их",
        "его",
        "её",
        "ее",
        "они",
        "она",
        "оно",
        "мы",
        "вы",
        "наш",
        "ваш",
        "свой",
        "свои",
        "своих",
        "это",
        "все",
        "всех",
        "всем",
        "всего",
        "один",
        "одна",
        "одно",
        "два",
        "три",
        "номер",
        "года",
        "год",
        "числа",
        "число",
        "пункт",
        "пункта",
        "статья",
        "статьи",
        "статьей",
        "часть",
        "части",
        "настоящий",
        "настоящего",
        "настоящей",
        "настоящим",
        "соответствии",
        "порядке",
        "согласно",
        "российской",
        "федерации",
        "области",
        "края",
        "района",
        "города",
    }
)


class TextSummarizer:
    """Выбирает самые информативные предложения текста.

    Используется частотный анализ слов, позиция предложения и наличие
    юридически значимых терминов. Результат детерминирован и не требует
    обращения к языковой модели.
    """

    def __init__(self, max_sentences: int = 5, max_chars: int = 1200) -> None:
        self._max_sentences = max(1, max_sentences)
        self._max_chars = max(200, max_chars)

    def summarize(self, text: str | None, *, title: str | None = None) -> str:
        """Строит краткую сводку, сохраняя порядок предложений."""
        normalized = _SPACE_RE.sub(" ", text or "").strip()
        if not normalized:
            return (title or "").strip()

        sentences = [
            sentence.strip()
            for sentence in _SENTENCE_RE.split(normalized)
            if sentence.strip()
        ]
        if len(sentences) <= 1:
            return self._truncate(sentences[0] if sentences else normalized)

        words_by_sentence = [
            self._tokenize(sentence) for sentence in sentences
        ]
        frequencies: dict[str, int] = {}
        for words in words_by_sentence:
            for word in words:
                frequencies[word] = frequencies.get(word, 0) + 1

        max_frequency = max(frequencies.values(), default=1)
        scores: list[float] = []
        for index, words in enumerate(words_by_sentence):
            unique = set(words)
            if not unique:
                scores.append(0.0)
                continue
            relevance = sum(
                frequencies[word] / max_frequency for word in unique
            ) / math.sqrt(len(words))
            position = self._position_bonus(index)
            terms = sum(
                1
                for term in _IMPORTANT_TERMS
                if term in sentences[index].lower()
            )
            score = relevance + position + min(terms, 4) * 0.8
            if len(sentences[index]) > 400:
                score -= 0.5
            scores.append(score)

        top_indices = sorted(
            range(len(sentences)),
            key=lambda index: scores[index],
            reverse=True,
        )[: self._max_sentences]
        selected = sorted(top_indices)
        summary = " ".join(sentences[index] for index in selected)
        return self._truncate(summary)

    def _tokenize(self, sentence: str) -> list[str]:
        return [
            word
            for word in _WORD_RE.findall(sentence.lower())
            if word not in _STOPWORDS
        ]

    def _position_bonus(self, index: int) -> float:
        if index == 0:
            return 2.0
        if index < 3:
            return 1.0
        if index < 8:
            return 0.4
        return 0.0

    def _truncate(self, value: str) -> str:
        if len(value) <= self._max_chars:
            return value
        cut = value[: self._max_chars - 1].rstrip()
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        return cut + "…"
