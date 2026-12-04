"""Лексическая проверка текста акта."""

import re

from ...schemas.review.act_document import ActDocument
from ...schemas.review.act_unit import ActUnit
from ...schemas.review.evidence_source import EvidenceSource
from ...schemas.review.finding_evidence import FindingEvidence
from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.review_category import ReviewCategory
from ...schemas.review.review_finding import ReviewFinding

_TYPO_RULES: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (
        re.compile(r"\bорганизщия\b", re.IGNORECASE),
        "организация",
        "Похоже на опечатку в слове «организация».",
    ),
    (
        re.compile(r"\bинструщия\b", re.IGNORECASE),
        "инструкция",
        "Похоже на опечатку в слове «инструкция».",
    ),
    (
        re.compile(r"\bделопроизвоство\b", re.IGNORECASE),
        "делопроизводство",
        "Похоже на опечатку в слове «делопроизводство».",
    ),
)

_GRAMMAR_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bв\s+соответствие\s+с\b", re.IGNORECASE), "в соответствии с"),
    (
        re.compile(
            r"\bв\s+течении\s+(?:месяца|года|дня|срока|периода|недели|квартала)\b",
            re.IGNORECASE,
        ),
        "в течение",
    ),
    (re.compile(r"\bне\s+смотря\s+на\b", re.IGNORECASE), "несмотря на"),
)

_STYLE_RULES: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (
        re.compile(r"\bи\s+т\.\s*д\.", re.IGNORECASE),
        "STYLE_VAGUE",
        "Сокращение «и т.д.» размывает норму.",
    ),
    (
        re.compile(r"\bи\s+т\.\s*п\.", re.IGNORECASE),
        "STYLE_VAGUE",
        "Сокращение «и т.п.» размывает норму.",
    ),
    (
        re.compile(r"\bпрочее\b", re.IGNORECASE),
        "STYLE_VAGUE",
        "Слово «прочее» делает перечень открытым и неопределённым.",
    ),
    (
        re.compile(r"\bкак\s+правило\b", re.IGNORECASE),
        "STYLE_VAGUE",
        "Оборот «как правило» допускает исключения и размывает норму.",
    ),
    (
        re.compile(r"\bпри\s+необходимости\b", re.IGNORECASE),
        "STYLE_VAGUE",
        "Оборот «при необходимости» не задаёт критерий необходимости.",
    ),
    (
        re.compile(r"\bв\s+случае\s+необходимости\b", re.IGNORECASE),
        "STYLE_VAGUE",
        "Оборот «в случае необходимости» не задаёт критерий необходимости.",
    ),
    (
        re.compile(
            r"\bсоответствующ(?:ий|ая|ее|ие|его|ему|им|их|ими)\b",
            re.IGNORECASE,
        ),
        "STYLE_VAGUE",
        "Слово «соответствующий» отсылает к неопределённому критерию.",
    ),
    (
        re.compile(r"\bряд\b", re.IGNORECASE),
        "STYLE_VAGUE",
        "Слово «ряд» не указывает точный состав.",
    ),
    (
        re.compile(r"\bнекоторые\b", re.IGNORECASE),
        "STYLE_VAGUE",
        "Слово «некоторые» не указывает точный состав.",
    ),
)

_TERM_PAIRS: tuple[tuple[str, str], ...] = (
    ("орган исполнительной власти", "исполнительный орган"),
    ("нормативный правовой акт", "нормативно-правовой акт"),
    ("Калининградская область", "Калининградская обл."),
)

_ABBREVIATIONS: dict[str, str] = {
    "РФ": "Российская Федерация",
    "НПА": "нормативный правовой акт",
    "ОРВ": "оценка регулирующего воздействия",
    "СЭД": "система электронного документооборота",
}

_MIXED_SCRIPT_RE = re.compile(
    r"\b(?:[А-Яа-яЁё]*[A-Za-z][А-Яа-яЁё]+|[A-Za-z]+[А-Яа-яЁё][А-Яа-яЁё]*)\b"
)
_OCR_NUMBER_RE = re.compile(r"\bN2\b")
_OCR_CHAR_RE = re.compile(r"[ЈЅІЇҐ]")
_BROKEN_FORMULA_RE = re.compile(
    r"\bп\s+о\s+с\s+т\s+а\s+н\s+о\s+в\s+л\s+я\s+[ею]\s+т\b",
    re.IGNORECASE,
)


class LexicalChecker:
    """Ищет языковые дефекты и отдельно — артефакты OCR."""

    def check(self, document: ActDocument) -> list[ReviewFinding]:
        findings: list[ReviewFinding] = []
        self._seen: set[tuple[str, str]] = set()
        self._ocr_used = document.parse_quality.ocr_used

        for unit in document.units:
            self._check_unit(unit, findings)
        self._check_document_balance(document, findings)
        self._check_terminology(document, findings)
        self._check_abbreviations(document, findings)
        return findings

    def _check_unit(
        self,
        unit: ActUnit,
        findings: list[ReviewFinding],
    ) -> None:
        if not unit.text.strip():
            return
        self._check_typos(unit, findings)
        self._check_grammar(unit, findings)
        self._check_style(unit, findings)
        self._check_ocr(unit, findings)

    def _check_typos(
        self,
        unit: ActUnit,
        findings: list[ReviewFinding],
    ) -> None:
        for pattern, replacement, explanation in _TYPO_RULES:
            match = pattern.search(unit.text)
            if match:
                if self._ocr_used:
                    self._add(
                        findings,
                        unit,
                        code="OCR_ARTIFACT",
                        severity=FindingSeverity.INFO,
                        title="Возможный артефакт OCR",
                        explanation=(
                            "Похоже на ошибку распознавания, а не на ошибку акта."
                        ),
                        recommendation="Сверить фрагмент с оригиналом PDF.",
                        start=match.start(),
                        end=match.end(),
                        confidence=0.9,
                    )
                    continue
                self._add(
                    findings,
                    unit,
                    code="TYPO_SUSPECTED",
                    severity=FindingSeverity.MINOR,
                    title="Возможная опечатка",
                    explanation=explanation,
                    recommendation=f"Проверить написание; вероятно: «{replacement}».",
                    start=match.start(),
                    end=match.end(),
                    auto_fixable=True,
                )

    def _check_grammar(
        self,
        unit: ActUnit,
        findings: list[ReviewFinding],
    ) -> None:
        for pattern, replacement in _GRAMMAR_RULES:
            match = pattern.search(unit.text)
            if match:
                self._add(
                    findings,
                    unit,
                    code="GRAMMAR_SUSPECTED",
                    severity=FindingSeverity.MINOR,
                    title="Возможная грамматическая ошибка",
                    explanation=(
                        f"Конструкция «{match.group(0)}» выглядит ошибочной."
                    ),
                    recommendation=f"Проверить написание; вероятно: «{replacement}».",
                    start=match.start(),
                    end=match.end(),
                    auto_fixable=True,
                )

    def _check_style(
        self,
        unit: ActUnit,
        findings: list[ReviewFinding],
    ) -> None:
        for pattern, code, explanation in _STYLE_RULES:
            match = pattern.search(unit.text)
            if match:
                self._add(
                    findings,
                    unit,
                    code=code,
                    severity=FindingSeverity.MINOR,
                    title="Размытая формулировка",
                    explanation=explanation,
                    recommendation="Уточнить формулировку или перечислить конкретные случаи.",
                    start=match.start(),
                    end=match.end(),
                )

    def _check_ocr(
        self,
        unit: ActUnit,
        findings: list[ReviewFinding],
    ) -> None:
        checks = (
            (_MIXED_SCRIPT_RE, "В слове смешаны кириллица и латиница."),
            (_OCR_NUMBER_RE, "«N2» похоже на распознанный знак «№»."),
            (_OCR_CHAR_RE, "В тексте есть символ, похожий на артефакт OCR."),
            (_BROKEN_FORMULA_RE, "Слово разорвано пробелами при распознавании."),
        )
        for pattern, explanation in checks:
            match = pattern.search(unit.text)
            if match:
                self._add(
                    findings,
                    unit,
                    code="OCR_ARTIFACT",
                    severity=FindingSeverity.INFO,
                    title="Артефакт OCR",
                    explanation=explanation,
                    recommendation="Сверить фрагмент с исходным PDF; не считать ошибкой акта.",
                    start=match.start(),
                    end=match.end(),
                    confidence=0.95,
                )

    def _check_document_balance(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        full_text = " ".join(unit.text for unit in document.units)
        quotes_balanced = full_text.count("«") == full_text.count("»")
        parentheses_balanced = full_text.count("(") == full_text.count(")")
        if quotes_balanced and parentheses_balanced:
            return
        unit = self._unbalanced_unit(
            document,
            quotes=not quotes_balanced,
            parentheses=not parentheses_balanced,
        )
        if unit is None and document.units:
            unit = document.units[0]
        if unit is None:
            return
        if not quotes_balanced:
            self._add_balance_finding(
                findings,
                unit,
                code="QUOTES_UNBALANCED",
                title="Непарные кавычки",
                explanation=(
                    "Количество открывающих и закрывающих кавычек "
                    "не совпадает во всём документе."
                ),
                ocr_title="Возможный артефакт OCR: кавычки",
                ocr_explanation=(
                    "Непарные кавычки могли возникнуть при распознавании."
                ),
            )
        if not parentheses_balanced:
            self._add_balance_finding(
                findings,
                unit,
                code="PARENTHESES_UNBALANCED",
                title="Непарные скобки",
                explanation=(
                    "Количество открывающих и закрывающих скобок "
                    "не совпадает во всём документе."
                ),
                ocr_title="Возможный артефакт OCR: скобки",
                ocr_explanation=(
                    "Непарные скобки могли возникнуть при распознавании."
                ),
            )

    def _unbalanced_unit(
        self,
        document: ActDocument,
        *,
        quotes: bool,
        parentheses: bool,
    ) -> ActUnit | None:
        for unit in document.units:
            if quotes and unit.text.count("«") != unit.text.count("»"):
                return unit
            if parentheses and unit.text.count("(") != unit.text.count(")"):
                return unit
        return None

    def _add_balance_finding(
        self,
        findings: list[ReviewFinding],
        unit: ActUnit,
        *,
        code: str,
        title: str,
        explanation: str,
        ocr_title: str,
        ocr_explanation: str,
    ) -> None:
        if self._ocr_used:
            self._add(
                findings,
                unit,
                code="OCR_ARTIFACT",
                severity=FindingSeverity.INFO,
                title=ocr_title,
                explanation=ocr_explanation,
                recommendation="Сверить фрагмент с оригиналом PDF.",
                start=0,
                end=len(unit.text),
                confidence=0.9,
            )
            return
        self._add(
            findings,
            unit,
            code=code,
            severity=FindingSeverity.MINOR,
            title=title,
            explanation=explanation,
            recommendation="Проверить парность.",
            start=0,
            end=len(unit.text),
            auto_fixable=True,
        )

    def _check_terminology(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        full_text = " ".join(unit.text for unit in document.units).casefold()
        for first, second in _TERM_PAIRS:
            if first.casefold() in full_text and second.casefold() in full_text:
                unit = self._unit_with(second, document)
                if unit is None:
                    continue
                position = unit.text.casefold().find(second.casefold())
                self._add(
                    findings,
                    unit,
                    code="TERMINOLOGY_INCONSISTENT",
                    severity=FindingSeverity.MINOR,
                    title="Непоследовательная терминология",
                    explanation=(
                        f"В документе встречаются оба варианта: "
                        f"«{first}» и «{second}»."
                    ),
                    recommendation="Выбрать один термин и использовать его по всему тексту.",
                    start=max(position, 0),
                    end=max(position, 0) + len(second),
                    confidence=0.8,
                )

    def _check_abbreviations(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        full_text = " ".join(unit.text for unit in document.units).casefold()
        for abbreviation, full_form in _ABBREVIATIONS.items():
            pattern = re.compile(rf"\b{re.escape(abbreviation)}\b")
            unit = next(
                (
                    item
                    for item in document.units
                    if pattern.search(item.text)
                ),
                None,
            )
            if unit is None:
                continue
            if abbreviation == "РФ":
                if re.search(r"российск\w*\s+федерац", full_text):
                    continue
            elif full_form.casefold() in full_text:
                continue
            match = pattern.search(unit.text)
            if match is None:
                continue
            self._add(
                findings,
                unit,
                code="ABBREVIATION_WITHOUT_DEFINITION",
                severity=FindingSeverity.INFO,
                title="Сокращение без расшифровки",
                explanation=(
                    f"Сокращение «{abbreviation}» использовано без полной формы "
                    f"«{full_form}»."
                ),
                recommendation="Расшифровать сокращение при первом употреблении.",
                start=match.start(),
                end=match.end(),
                confidence=0.75,
            )

    def _unit_with(
        self,
        text: str,
        document: ActDocument,
    ) -> ActUnit | None:
        normalized = text.casefold()
        return next(
            (
                unit
                for unit in document.units
                if normalized in unit.text.casefold()
            ),
            None,
        )

    def _add(
        self,
        findings: list[ReviewFinding],
        unit: ActUnit,
        *,
        code: str,
        severity: FindingSeverity,
        title: str,
        explanation: str,
        recommendation: str,
        start: int,
        end: int,
        confidence: float = 0.85,
        auto_fixable: bool = False,
    ) -> None:
        key = (code, unit.id)
        if key in self._seen:
            return
        self._seen.add(key)
        findings.append(
            ReviewFinding(
                id=f"L-{len(findings) + 1:03d}",
                category=ReviewCategory.LEXICAL,
                type=code,
                severity=severity,
                title=title,
                evidence=[self._evidence(unit, start, end)],
                explanation=explanation,
                recommendation=recommendation,
                confidence=confidence,
                auto_fixable=auto_fixable,
            )
        )

    def _evidence(
        self,
        unit: ActUnit,
        start: int,
        end: int,
    ) -> FindingEvidence:
        left = max(0, start - 70)
        right = min(len(unit.text), end + 70)
        quote = unit.text[left:right]
        quote = re.sub(r"\s+", " ", quote).strip()
        if left > 0:
            quote = f"…{quote}"
        if right < len(unit.text):
            quote = f"{quote}…"
        return FindingEvidence(
            source=EvidenceSource.DOCUMENT,
            unit_id=unit.id,
            page_from=unit.page_from,
            page_to=unit.page_to,
            quote=quote or unit.text,
            path=unit.path or None,
            confidence=unit.confidence,
        )
