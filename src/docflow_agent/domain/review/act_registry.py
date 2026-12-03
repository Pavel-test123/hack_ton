"""Поиск акта в локальном реестре."""

from ...schemas.review.act_record import ActRecord
from ...schemas.review.normative_reference import NormativeReference


class ActRegistry:
    """Сопоставляет ссылку с записью реестра по типу, номеру и дате."""

    def __init__(self, acts: list[ActRecord]) -> None:
        self._acts = acts

    def count(self) -> int:
        return len(self._acts)

    def find(self, reference: NormativeReference) -> ActRecord | None:
        if not reference.number:
            return None
        candidates = [
            act
            for act in self._acts
            if self._same_type(act.act_type, reference.act_type)
            and self._normalize_number(act.number)
            == self._normalize_number(reference.number)
        ]
        if not candidates:
            return None
        if reference.date is not None:
            for act in candidates:
                if act.date == reference.date:
                    return act
        return candidates[0]

    def _same_type(self, first: str, second: str) -> bool:
        return self._normalize_type(first) == self._normalize_type(second)

    def _normalize_type(self, value: str) -> str:
        text = value.casefold()
        if "федеральн" in text and "закон" in text:
            return "федеральный закон"
        if "указ" in text:
            return "указ"
        if "постановлен" in text:
            return "постановление"
        if "распоряжен" in text:
            return "распоряжение"
        if "приказ" in text:
            return "приказ"
        if "закон" in text:
            return "закон"
        return text.strip()

    def _normalize_number(self, value: str) -> str:
        return value.replace("–", "-").replace("—", "-").replace(" ", "").upper()
