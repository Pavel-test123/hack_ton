"""Детерминированный ответ на вопрос о документе без LLM."""

import re

from .document_answer_draft import DocumentAnswerDraft

_WORD_RE = re.compile(r"[а-яёa-z0-9]{4,}", re.IGNORECASE)
_SENTENCE_RE = re.compile(r"(?<=[.!?;])\s+|\n+")
_PARAGRAPH_RE = re.compile(r"\n\s*\n")
_GENERIC_QUESTION_RE = re.compile(
    r"\b(о\s+ч[её]м|кратко|суть|главное|содержан\w*|о\s+документе)\b"
)

_DEFAULT_QUESTIONS = [
    "О чём этот документ?",
    "Какие сроки вступления в силу?",
    "Кого касается документ?",
    "Какие поручения содержит документ?",
]

_STOP_WORDS = frozenset(
    {
        "этот",
        "этого",
        "этом",
        "какой",
        "какие",
        "каких",
        "каком",
        "какая",
        "который",
        "которая",
        "которые",
        "нужно",
        "можно",
        "документ",
        "документа",
        "документе",
        "скажи",
        "скажите",
        "уточни",
        "уточните",
        "расскажи",
        "расскажите",
        "пожалуйста",
    }
)

_MAX_FRAGMENT_CHARS = 700
_MAX_QUOTES = 3


class ExtractiveDocumentAnswerer:
    """Ищет ответ в тексте документа по совпадению ключевых слов."""

    def answer(
        self,
        *,
        title: str,
        metadata: str,
        text: str,
        question: str,
        history: list[tuple[str, str]],
    ) -> DocumentAnswerDraft:
        """Возвращает релевантные фрагменты документа или честный отказ."""
        del history  # Фолбэк не учитывает контекст диалога.
        fragments = self._relevant_fragments(question, text)

        if fragments:
            body = "\n\n".join(f"«{fragment}»" for fragment in fragments)
            return DocumentAnswerDraft(
                answer=(
                    "LLM недоступна, поэтому показываю наиболее релевантные фрагменты "
                    f"документа «{title}»:\n\n{body}"
                ),
                method="extractive",
                quotes=fragments,
                suggested_questions=list(_DEFAULT_QUESTIONS),
            )

        if not text.strip():
            details = metadata or "не указаны"
            return DocumentAnswerDraft(
                answer=(
                    f"В документе «{title}» не извлечён текст, поэтому ответить по "
                    "содержанию нельзя. Доступные реквизиты: "
                    f"{details}. Откройте официальную страницу или PDF и проверьте "
                    "полный текст."
                ),
                method="extractive",
                quotes=[],
                suggested_questions=list(_DEFAULT_QUESTIONS),
            )

        return DocumentAnswerDraft(
            answer=(
                f"В тексте документа «{title}» не нашлось фрагмента, который прямо "
                "отвечает на вопрос. Попробуйте переформулировать вопрос, назвать "
                "пункт документа или уточнить, что именно нужно найти."
            ),
            method="extractive",
            quotes=[],
            suggested_questions=list(_DEFAULT_QUESTIONS),
        )

    def _relevant_fragments(self, question: str, text: str) -> list[str]:
        fragments = self._fragments(text)
        if not fragments:
            return []

        question_tokens = self._tokens(question)
        if not question_tokens or _GENERIC_QUESTION_RE.search(question.casefold()):
            return fragments[:2]

        scored: list[tuple[int, int, str]] = []
        for index, fragment in enumerate(fragments):
            score = self._score(self._tokens(fragment), question_tokens)
            if score:
                scored.append((score, index, fragment))

        if not scored:
            return []

        scored.sort(key=lambda item: (-item[0], item[1]))
        selected = sorted(scored[:_MAX_QUOTES], key=lambda item: item[1])
        return [fragment for _, _, fragment in selected]

    @staticmethod
    def _fragments(text: str) -> list[str]:
        fragments: list[str] = []
        normalized = text.replace("\r\n", "\n")
        for paragraph in _PARAGRAPH_RE.split(normalized):
            block = " ".join(paragraph.split())
            if len(block) < 40:
                continue
            if len(block) <= _MAX_FRAGMENT_CHARS:
                sentences = [
                    sentence.strip()
                    for sentence in _SENTENCE_RE.split(block)
                    if len(sentence.strip()) >= 40
                ]
                fragments.extend(sentences if len(sentences) > 1 else [block])
                continue
            for sentence in _SENTENCE_RE.split(block):
                fragment = sentence.strip()
                if len(fragment) >= 40:
                    fragments.append(fragment[:_MAX_FRAGMENT_CHARS])
        return fragments

    @staticmethod
    def _tokens(value: str) -> set[str]:
        return {
            token
            for token in _WORD_RE.findall(value.casefold())
            if token not in _STOP_WORDS
        }

    @staticmethod
    def _score(fragment_tokens: set[str], question_tokens: set[str]) -> int:
        score = 0
        for token in fragment_tokens:
            for question_token in question_tokens:
                if token == question_token:
                    score += 2
                    break
                if (
                    len(token) >= 5
                    and len(question_token) >= 5
                    and token[:5] == question_token[:5]
                ):
                    score += 1
                    break
        return score
