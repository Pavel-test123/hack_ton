"""Проверка структуры и реквизитов нормализованного акта."""

import re

from ...schemas.drafts.draft_type import DraftType
from ...schemas.review.act_document import ActDocument
from ...schemas.review.act_unit import ActUnit
from ...schemas.review.act_unit_kind import ActUnitKind
from ...schemas.review.evidence_source import EvidenceSource
from ...schemas.review.finding_evidence import FindingEvidence
from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.review_category import ReviewCategory
from ...schemas.review.review_finding import ReviewFinding

_EXPECTED_KIND: dict[DraftType, str] = {
    DraftType.GOVERNMENT_RESOLUTION: "постановление",
    DraftType.GOVERNMENT_ORDER: "распоряжение",
    DraftType.GOVERNOR_DECREE: "указ",
    DraftType.GOVERNOR_ORDER: "распоряжение",
}
_EXPECTED_ISSUER: dict[DraftType, str] = {
    DraftType.GOVERNMENT_RESOLUTION: "правительство",
    DraftType.GOVERNMENT_ORDER: "правительство",
    DraftType.GOVERNOR_DECREE: "губернатор",
    DraftType.GOVERNOR_ORDER: "губернатор",
}
_ATTACHMENT_REF_RE = re.compile(
    r"приложени[еяюи](?:м)?\s*(?:№\s*)?(\d+)",
    re.IGNORECASE,
)
_ATTACHMENT_MENTION_RE = re.compile(
    r"приложени[еяюи](?:м)?\b",
    re.IGNORECASE,
)
_CLAUSE_REF_RE = re.compile(r"пункт(?:ом|а|у|е)?\s+(\d+)", re.IGNORECASE)
_ARTICLE_REF_RE = re.compile(r"стать(?:я|и|е|ю|ей)\s+(\d+)", re.IGNORECASE)
_CHAPTER_REF_RE = re.compile(r"глав(?:а|ы|е|у|ой)\s+(\d+)", re.IGNORECASE)
_EXTERNAL_ATTACHMENT_RE = re.compile(
    r"приложени[еяюи]\w*\s+к\s+"
    r"(?:соглашени|договор|контракт|закон|указ|приказ|акт|регламент|положени|правил)\w*",
    re.IGNORECASE,
)


class StructureChecker:
    """Находит формальные дефекты структуры и реквизитов."""

    def check(self, document: ActDocument) -> list[ReviewFinding]:
        findings: list[ReviewFinding] = []
        self._check_type(document, findings)
        self._check_metadata(document, findings)
        self._check_clauses(document, findings)
        self._check_subclauses(document, findings)
        self._check_units_sequence(
            findings,
            units=self._main_units(document, ActUnitKind.CHAPTER),
            prefix="CHAPTER",
            label="главы",
            requirement_id="R04",
        )
        self._check_units_sequence(
            findings,
            units=self._main_units(document, ActUnitKind.ARTICLE),
            prefix="ARTICLE",
            label="статьи",
            requirement_id="R04",
        )
        self._check_attachments(document, findings)
        self._check_internal_references(document, findings)
        self._check_signature(document, findings)
        self._check_executor(document, findings)
        return findings

    def _check_type(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        if document.document_type is None:
            self._add(
                findings,
                code="TYPE_NOT_DETECTED",
                severity=FindingSeverity.MAJOR,
                title="Тип акта не определён",
                explanation=(
                    "Не удалось однозначно выбрать один из четырёх профилей, "
                    "поэтому профильные проверки структуры не применялись."
                ),
                recommendation="Уточнить вид акта и автора документа.",
                requirement_id="R01",
                evidence=self._context_evidence(document),
                confidence=0.9,
            )
            return

        expected_kind = _EXPECTED_KIND[document.document_type]
        printed_kind = self._normalize(document.metadata.printed_kind or "")
        if printed_kind and expected_kind not in printed_kind:
            self._add(
                findings,
                code="KIND_MISMATCH",
                severity=FindingSeverity.CRITICAL,
                title="Вид акта не совпадает с профилем",
                explanation=(
                    f"Документ определён как {document.document_type.value}, "
                    f"но в шапке указано «{document.metadata.printed_kind}»."
                ),
                recommendation="Проверить вид акта и выбрать правильный профиль.",
                requirement_id="R01",
                evidence=self._context_evidence(document),
                confidence=0.95,
                requires_legal_review=True,
            )

        expected_issuer = _EXPECTED_ISSUER[document.document_type]
        issuer = self._normalize(document.metadata.issuer or "")
        if issuer and expected_issuer not in issuer:
            self._add(
                findings,
                code="ISSUER_MISMATCH",
                severity=FindingSeverity.CRITICAL,
                title="Автор акта не совпадает с профилем",
                explanation=(
                    f"Для профиля {document.document_type.value} ожидается автор "
                    f"«{expected_issuer}», но в документе указано "
                    f"«{document.metadata.issuer}»."
                ),
                recommendation="Проверить автора акта и его полномочия.",
                requirement_id="R01",
                evidence=self._context_evidence(document),
                confidence=0.9,
                requires_legal_review=True,
            )

    def _check_metadata(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        metadata = document.metadata
        context = self._context_evidence(document)

        if not self._has_text(metadata.title):
            self._add(
                findings,
                code="TITLE_MISSING",
                severity=FindingSeverity.MAJOR,
                title="Не найден заголовок акта",
                explanation="Заголовок о предмете регулирования отсутствует.",
                recommendation="Добавить краткий заголовок без точки в конце.",
                requirement_id="R03",
                evidence=context,
            )
        elif (metadata.title or "").strip().endswith("."):
            self._add(
                findings,
                code="TITLE_TRAILING_PERIOD",
                severity=FindingSeverity.MINOR,
                title="Точка в конце заголовка",
                explanation="Заголовок акта не должен заканчиваться точкой.",
                recommendation="Убрать точку в конце заголовка.",
                requirement_id="R03",
                evidence=self._metadata_evidence(document, "/title", metadata.title),
                confidence=0.95,
                auto_fixable=True,
            )

        for code, label, value, requirement_id in (
            ("ISSUER_MISSING", "автор акта", metadata.issuer, "R01"),
            ("KIND_MISSING", "вид акта", metadata.printed_kind, "R01"),
            ("DATE_MISSING", "дата акта", metadata.document_date, "R06"),
            (
                "REGISTRATION_NUMBER_MISSING",
                "регистрационный номер",
                metadata.registration_number,
                "R06",
            ),
            ("PLACE_MISSING", "место издания", metadata.place, "R02"),
        ):
            if not self._has_text(value):
                self._add(
                    findings,
                    code=code,
                    severity=FindingSeverity.MAJOR,
                    title=f"Не найден {label}",
                    explanation=f"В документе не удалось найти {label}.",
                    recommendation=f"Проверить наличие {label} в шапке документа.",
                    requirement_id=requirement_id,
                    evidence=context,
                )

        place = self._normalize(metadata.place or "")
        if (
            document.document_type is not None
            and place
            and "калининград" not in place
        ):
            self._add(
                findings,
                code="PLACE_MISMATCH",
                severity=FindingSeverity.MAJOR,
                title="Неверное место издания",
                explanation=(
                    f"Для этих актов ожидается «Калининград», "
                    f"но указано «{metadata.place}»."
                ),
                recommendation="Проверить место издания.",
                requirement_id="R02",
                evidence=self._metadata_evidence(document, "/place", metadata.place),
                requires_legal_review=True,
            )

        if not self._has_text(metadata.preamble):
            self._add(
                findings,
                code="PREAMBLE_NOT_FOUND",
                severity=FindingSeverity.INFO,
                title="Преамбула не найдена",
                explanation=(
                    "Преамбула не является безусловно обязательной, "
                    "но для этого акта стоит проверить её наличие."
                ),
                recommendation="Проверить, требуется ли преамбула по профилю акта.",
                requirement_id="R05",
                evidence=context,
            )

    def _check_clauses(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        clauses = self._main_units(document, ActUnitKind.CLAUSE)
        if not clauses:
            if self._uses_article_structure(document):
                return
            self._add(
                findings,
                code="CLAUSES_MISSING",
                severity=(
                    FindingSeverity.CRITICAL
                    if document.document_type is not None
                    else FindingSeverity.MAJOR
                ),
                title="Не найдена постановляющая часть",
                explanation="В документе отсутствуют пункты распорядительной части.",
                recommendation="Проверить структуру акта и наличие пунктов.",
                requirement_id="R04",
                evidence=self._context_evidence(document),
                confidence=0.95,
            )
            return

        for unit in clauses:
            if not self._has_text(unit.text):
                self._add(
                    findings,
                    code="CLAUSE_TEXT_EMPTY",
                    severity=FindingSeverity.MAJOR,
                    title="Пустой пункт акта",
                    explanation=f"Пункт {unit.number or '?'} не содержит текста.",
                    recommendation="Заполнить текст пункта.",
                    requirement_id="R04",
                    evidence=[self._evidence(unit)],
                    auto_fixable=False,
                )

        self._check_units_sequence(
            findings,
            units=clauses,
            prefix="CLAUSE",
            label="пункты",
            requirement_id="R04",
        )

    def _check_subclauses(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        subclauses = self._main_units(document, ActUnitKind.SUBCLAUSE)
        if not subclauses:
            return

        by_parent: dict[str | None, list[ActUnit]] = {}
        for unit in subclauses:
            by_parent.setdefault(unit.parent_id, []).append(unit)

        for parent_id, units in by_parent.items():
            parent = next(
                (item for item in document.units if item.id == parent_id),
                None,
            )
            if parent is None:
                parent = self._find_parent_for_subclause(units[0], document)
            if parent is None:
                self._add(
                    findings,
                    code="SUBCLAUSE_WITHOUT_PARENT",
                    severity=FindingSeverity.MAJOR,
                    title="Подпункт без родительского пункта",
                    explanation="Не удалось определить пункт, к которому относится подпункт.",
                    recommendation="Проверить нумерацию и вложенность подпунктов.",
                    requirement_id="R04",
                    evidence=[self._evidence(units[0])],
                )
                continue

            expected_prefix = f"{parent.number}."
            for unit in units:
                if not (unit.number or "").startswith(expected_prefix):
                    self._add(
                        findings,
                        code="SUBCLAUSE_PARENT_MISMATCH",
                        severity=FindingSeverity.MAJOR,
                        title="Номер подпункта не совпадает с пунктом",
                        explanation=(
                            f"Подпункт «{unit.number}» находится внутри пункта "
                            f"«{parent.number}»."
                        ),
                        recommendation="Исправить нумерацию подпункта.",
                        requirement_id="R04",
                        evidence=[self._evidence(unit)],
                    )

            suffixes: list[tuple[int, ActUnit]] = []
            for unit in units:
                parts = (unit.number or "").split(".")
                if len(parts) < 2 or not parts[-1].isdigit():
                    self._add(
                        findings,
                        code="SUBCLAUSE_NUMBER_INVALID",
                        severity=FindingSeverity.MINOR,
                        title="Некорректный номер подпункта",
                        explanation=f"Не удалось разобрать номер «{unit.number}».",
                        recommendation="Проверить формат нумерации подпункта.",
                        requirement_id="R04",
                        evidence=[self._evidence(unit)],
                    )
                    continue
                suffixes.append((int(parts[-1]), unit))
            self._check_numeric_sequence(
                findings,
                suffixes,
                prefix="SUBCLAUSE",
                label="подпункты",
                requirement_id="R04",
            )

    def _check_units_sequence(
        self,
        findings: list[ReviewFinding],
        *,
        units: list[ActUnit],
        prefix: str,
        label: str,
        requirement_id: str,
    ) -> None:
        groups = self._group_by_parent(units)
        if self._restarts_per_parent(groups):
            for group_units in groups.values():
                self._check_sequence(
                    findings,
                    units=group_units,
                    prefix=prefix,
                    label=label,
                    requirement_id=requirement_id,
                )
            return
        self._check_sequence(
            findings,
            units=units,
            prefix=prefix,
            label=label,
            requirement_id=requirement_id,
        )

    def _group_by_parent(self, units: list[ActUnit]) -> dict[str | None, list[ActUnit]]:
        groups: dict[str | None, list[ActUnit]] = {}
        for unit in units:
            groups.setdefault(unit.parent_id, []).append(unit)
        return groups

    def _restarts_per_parent(
        self,
        groups: dict[str | None, list[ActUnit]],
    ) -> bool:
        if len(groups) < 2:
            return False
        starts: list[int] = []
        for units in groups.values():
            numbers = [
                int(unit.number)
                for unit in units
                if (unit.number or "").isdigit()
            ]
            if numbers:
                starts.append(min(numbers))
        return bool(starts) and all(number == 1 for number in starts)

    def _check_sequence(
        self,
        findings: list[ReviewFinding],
        *,
        units: list[ActUnit],
        prefix: str,
        label: str,
        requirement_id: str,
    ) -> None:
        if not units:
            return
        entries: list[tuple[int, ActUnit]] = []
        for unit in units:
            number = (unit.number or "").strip()
            if not number.isdigit():
                self._add(
                    findings,
                    code=f"{prefix}_NUMBER_INVALID",
                    severity=FindingSeverity.MINOR,
                    title=f"Некорректный номер: {label}",
                    explanation=f"Не удалось разобрать номер «{unit.number}».",
                    recommendation=f"Проверить формат нумерации: {label}.",
                    requirement_id=requirement_id,
                    evidence=[self._evidence(unit)],
                )
                continue
            entries.append((int(number), unit))
        self._check_numeric_sequence(
            findings,
            entries,
            prefix=prefix,
            label=label,
            requirement_id=requirement_id,
        )

    def _check_numeric_sequence(
        self,
        findings: list[ReviewFinding],
        entries: list[tuple[int, ActUnit]],
        *,
        prefix: str,
        label: str,
        requirement_id: str,
    ) -> None:
        if not entries:
            return
        numbers = [number for number, _ in entries]
        duplicates = sorted(
            {number for number in numbers if numbers.count(number) > 1}
        )
        if duplicates:
            evidence = [
                self._evidence(unit)
                for number, unit in entries
                if number in duplicates
            ]
            self._add(
                findings,
                code=f"{prefix}_NUMBER_DUPLICATE",
                severity=FindingSeverity.MAJOR,
                title=f"Дублируются номера: {label}",
                explanation=(
                    "Повторяются номера: "
                    + ", ".join(str(number) for number in duplicates)
                    + "."
                ),
                recommendation=f"Исправить сквозную нумерацию: {label}.",
                requirement_id=requirement_id,
                evidence=evidence,
            )

        missing = sorted(
            set(range(min(numbers), max(numbers) + 1)) - set(numbers)
        )
        if missing:
            self._add(
                findings,
                code=f"{prefix}_NUMBER_GAP",
                severity=FindingSeverity.MAJOR,
                title=f"Пропущены номера: {label}",
                explanation=(
                    "В нумерации отсутствуют: "
                    + ", ".join(str(number) for number in missing)
                    + "."
                ),
                recommendation=f"Восстановить последовательную нумерацию: {label}.",
                requirement_id=requirement_id,
                evidence=[self._evidence(entries[0][1])],
            )

    def _check_attachments(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        references: list[tuple[int, ActUnit]] = []
        mentions: list[ActUnit] = []
        for unit in self._main_units(document):
            for match in _ATTACHMENT_REF_RE.finditer(unit.text):
                if self._is_external_attachment_reference(
                    unit.text,
                    match.start(),
                    match.end(),
                ):
                    continue
                references.append((int(match.group(1)), unit))
            for match in _ATTACHMENT_MENTION_RE.finditer(unit.text):
                if self._is_external_attachment_reference(
                    unit.text,
                    match.start(),
                    match.end(),
                ):
                    continue
                mentions.append(unit)
                break

        if mentions and not document.attachments:
            self._add(
                findings,
                code="ATTACHMENT_MISSING",
                severity=FindingSeverity.CRITICAL,
                title="Ссылка на приложение без приложения",
                explanation="В тексте есть ссылка на приложение, но приложений не найдено.",
                recommendation="Добавить приложение или убрать ссылку на него.",
                requirement_id="R09",
                evidence=[self._evidence(mentions[0])],
                requires_legal_review=True,
            )
            return

        if document.attachments:
            for number, unit in references:
                if number > len(document.attachments):
                    self._add(
                        findings,
                        code="ATTACHMENT_MISSING",
                        severity=FindingSeverity.CRITICAL,
                        title=f"Не найдено приложение {number}",
                        explanation=(
                            f"В тексте есть ссылка на приложение {number}, "
                            f"но в документе только {len(document.attachments)} "
                            f"приложени(е/я)."
                        ),
                        recommendation="Добавить приложение или исправить ссылку.",
                        requirement_id="R09",
                        evidence=[self._evidence(unit)],
                        requires_legal_review=True,
                    )
            if not mentions:
                attachment = document.attachments[0]
                self._add(
                    findings,
                    code="ATTACHMENT_NOT_REFERENCED",
                    severity=FindingSeverity.INFO,
                    title="Приложение не упоминается в тексте",
                    explanation="В документе есть приложение, но ссылки на него не найдено.",
                    recommendation="Проверить, должна ли быть ссылка на приложение.",
                    requirement_id="R09",
                    evidence=[
                        FindingEvidence(
                            source=EvidenceSource.DOCUMENT,
                            quote=attachment.title or "Приложение",
                            page_from=attachment.page_from,
                            page_to=attachment.page_to,
                            path=f"/attachments/{document.attachments.index(attachment)}",
                        )
                    ],
                )
            for attachment in document.attachments:
                if not self._has_text(attachment.title):
                    self._add(
                        findings,
                        code="ATTACHMENT_TITLE_MISSING",
                        severity=FindingSeverity.MINOR,
                        title="У приложения нет заголовка",
                        explanation="Не удалось извлечь заголовок приложения.",
                        recommendation="Проверить заголовок приложения.",
                        requirement_id="R09",
                        evidence=[],
                    )

    def _is_external_attachment_reference(
        self,
        text: str,
        start: int,
        end: int,
    ) -> bool:
        window = text[start : min(len(text), end + 80)].casefold()
        if "настоящ" in window:
            return False
        return bool(_EXTERNAL_ATTACHMENT_RE.search(window))

    def _check_internal_references(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        clauses = self._all_units(document, ActUnitKind.CLAUSE)
        articles = self._all_units(document, ActUnitKind.ARTICLE)
        chapters = self._all_units(document, ActUnitKind.CHAPTER)
        clause_numbers = self._numbers(clauses)
        article_numbers = self._numbers(articles)
        chapter_numbers = self._numbers(chapters)

        checks = (
            (_CLAUSE_REF_RE, clause_numbers, "пункт", "R04"),
            (_ARTICLE_REF_RE, article_numbers, "статья", "R04"),
            (_CHAPTER_REF_RE, chapter_numbers, "глава", "R04"),
        )
        seen: set[tuple[str, int]] = set()
        for unit in self._all_units(document):
            for pattern, existing, label, requirement_id in checks:
                for match in pattern.finditer(unit.text):
                    if not self._is_internal_reference(unit.text, match.start()):
                        continue
                    number = int(match.group(1))
                    key = (label, number)
                    if number in existing or key in seen:
                        continue
                    seen.add(key)
                    self._add(
                        findings,
                        code="INTERNAL_REFERENCE_MISSING",
                        severity=FindingSeverity.MAJOR,
                        title=f"Ссылка на несуществующую {label}у",
                        explanation=(
                            f"В тексте есть ссылка на {label} {number}, "
                            f"но такой структурной единицы нет."
                        ),
                        recommendation="Исправить ссылку или добавить пропущенную единицу.",
                        requirement_id=requirement_id,
                        evidence=[self._evidence(unit)],
                    )

    def _check_signature(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        signatures = [
            unit for unit in document.units if unit.kind is ActUnitKind.SIGNATURE
        ]
        if not signatures:
            self._add(
                findings,
                code="SIGNATURE_MISSING",
                severity=FindingSeverity.INFO,
                title="Не найдена подпись",
                explanation=(
                    "В копии или скане блок подписи может отсутствовать. "
                    "Для проекта акта подпись проверяется по оригиналу."
                ),
                recommendation=(
                    "Проверить наличие должности и расшифровки подписи "
                    "в оригинале документа."
                ),
                requirement_id="R07",
                evidence=self._tail_evidence(document),
                requires_legal_review=False,
            )
            return
        for unit in signatures:
            if len(unit.text.strip()) < 10:
                self._add(
                    findings,
                    code="SIGNATURE_TEXT_SHORT",
                    severity=FindingSeverity.MINOR,
                    title="Подпись выглядит неполной",
                    explanation="В блоке подписи слишком мало текста для должности и ФИО.",
                    recommendation="Проверить должность и расшифровку подписи.",
                    requirement_id="R07",
                    evidence=[self._evidence(unit)],
                )

    def _check_executor(
        self,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> None:
        if any(unit.kind is ActUnitKind.EXECUTOR for unit in document.units):
            return
        self._add(
            findings,
            code="EXECUTOR_NOT_FOUND",
            severity=FindingSeverity.INFO,
            title="Исполнитель не найден",
            explanation=(
                "В публичном скане исполнитель может отсутствовать; "
                "для проекта акта он требуется по R08."
            ),
            recommendation="Проверить исполнителя на обороте листа проекта.",
            requirement_id="R08",
            evidence=self._context_evidence(document),
        )

    def _main_units(
        self,
        document: ActDocument,
        kind: ActUnitKind | None = None,
    ) -> list[ActUnit]:
        units = [
            unit
            for unit in document.units
            if not unit.path.startswith("/attachments/")
        ]
        if kind is None:
            return units
        return [unit for unit in units if unit.kind is kind]

    def _all_units(
        self,
        document: ActDocument,
        kind: ActUnitKind | None = None,
    ) -> list[ActUnit]:
        if kind is None:
            return list(document.units)
        return [unit for unit in document.units if unit.kind is kind]

    def _uses_article_structure(self, document: ActDocument) -> bool:
        return bool(self._main_units(document, ActUnitKind.ARTICLE))

    def _find_parent_for_subclause(
        self,
        unit: ActUnit,
        document: ActDocument,
    ) -> ActUnit | None:
        number = unit.number or ""
        if "." not in number:
            return None
        prefix = number.rsplit(".", 1)[0]
        kinds = {
            ActUnitKind.CLAUSE,
            ActUnitKind.ARTICLE,
            ActUnitKind.CHAPTER,
        }
        return next(
            (
                item
                for item in document.units
                if item.kind in kinds and item.number == prefix
            ),
            None,
        )

    def _numbers(self, units: list[ActUnit]) -> set[int]:
        return {
            int(unit.number)
            for unit in units
            if (unit.number or "").isdigit()
        }

    def _is_internal_reference(self, text: str, position: int) -> bool:
        window = text[position : position + 140]
        return "настоящ" in window.casefold()

    def _evidence(self, unit: ActUnit) -> FindingEvidence:
        return FindingEvidence(
            source=EvidenceSource.DOCUMENT,
            unit_id=unit.id,
            page_from=unit.page_from,
            page_to=unit.page_to,
            quote=unit.text,
            path=unit.path or None,
            confidence=unit.confidence,
        )

    def _context_evidence(
        self,
        document: ActDocument,
    ) -> list[FindingEvidence]:
        if not document.units:
            return []
        return [self._evidence(document.units[0])]

    def _tail_evidence(
        self,
        document: ActDocument,
    ) -> list[FindingEvidence]:
        if not document.units:
            return []
        return [self._evidence(document.units[-1])]

    def _metadata_evidence(
        self,
        document: ActDocument,
        path: str,
        quote: str | None,
    ) -> list[FindingEvidence]:
        if not self._has_text(quote):
            return self._context_evidence(document)
        return [
            FindingEvidence(
                source=EvidenceSource.DOCUMENT,
                quote=quote or "",
                page_from=1,
                path=path,
            )
        ]

    def _add(
        self,
        findings: list[ReviewFinding],
        *,
        code: str,
        severity: FindingSeverity,
        title: str,
        explanation: str,
        recommendation: str,
        requirement_id: str | None = None,
        evidence: list[FindingEvidence] | None = None,
        confidence: float = 0.85,
        auto_fixable: bool = False,
        requires_legal_review: bool = False,
    ) -> None:
        findings.append(
            ReviewFinding(
                id=f"S-{len(findings) + 1:03d}",
                category=ReviewCategory.STRUCTURE,
                type=code,
                severity=severity,
                title=title,
                evidence=evidence or [],
                requirement_id=requirement_id,
                explanation=explanation,
                recommendation=recommendation,
                confidence=confidence,
                auto_fixable=auto_fixable,
                requires_legal_review=requires_legal_review,
            )
        )

    def _has_text(self, value: str | None) -> bool:
        return bool(value and value.strip())

    def _normalize(self, value: str) -> str:
        text = value.casefold().replace("ё", "е")
        return re.sub(r"\s+", " ", text).strip()
