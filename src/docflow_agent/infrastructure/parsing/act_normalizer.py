"""Нормализация извлечённого текста PDF в структуру ActDocument."""

import re
from collections.abc import Iterator
from itertools import count

from ...schemas.review.act_attachment import ActAttachment
from ...schemas.review.act_document import ActDocument
from ...schemas.review.act_metadata import ActMetadata
from ...schemas.review.act_unit import ActUnit
from ...schemas.review.act_unit_kind import ActUnitKind
from ...schemas.review.parse_quality import ParseQuality
from ...schemas.review.parse_quality_status import ParseQualityStatus

_KIND_RE = re.compile(r"^(постановление|распоряжение|указ)\b", re.IGNORECASE)
_DATE_RE = re.compile(
    r"(?:от\s+)?(\d{1,2}\s+[а-яё]+\s+\d{4}(?:\s*г\.)?)",
    re.IGNORECASE,
)
_DATE_DOTTED_RE = re.compile(r"\b(\d{2}\.\d{2}\.\d{4})\b")
_DATE_DOTTED_START_RE = re.compile(r"^\d{2}\.\d{2}\.\d{4}\b")
_DATE_LINE_RE = re.compile(
    r"^(?:от\s+)?\d{1,2}\s+[а-яё]+\s+\d{4}"
    r"(?:\s*(?:года|г\.))?.*(?:№|N2|N)\s*\d+",
    re.IGNORECASE,
)
_DATE_DOTTED_LINE_RE = re.compile(
    r"^(?:от\s+)?\d{2}\.\d{2}\.\d{4}.*(?:№|N2|N)\s*\d+",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"(?:№|N2|N)\s*(\d+(?:-[а-яё]+)?)", re.IGNORECASE)
_TITLE_START_RE = re.compile(r"^(об|о)\s+", re.IGNORECASE)
_PREAMBLE_RE = re.compile(
    r"^(в соответствии|на основании|руководствуясь|в целях|в связи|"
    r"во исполнение|правительство\b.*\bпостановляет|постановляю|постановляет)",
    re.IGNORECASE,
)
_FORMULA_RE = re.compile(r"\b(постановляет|постановляю)\b", re.IGNORECASE)
_CHAPTER_RE = re.compile(
    r"^глава\s+([0-9]+|[ivxlcdm]+)\.?\s*(.*)$",
    re.IGNORECASE,
)
_ARTICLE_RE = re.compile(
    r"^статья\s+([0-9]+(?:\.[0-9]+)?)\.?\s*(.*)$",
    re.IGNORECASE,
)
_SUBCLAUSE_RE = re.compile(r"^(\d+)\.(\d+)[.)]?\s+(.*)$")
_CLAUSE_RE = re.compile(r"^(\d+)\.\s+(.*)$")
_OCR_CLAUSE_RE = re.compile(r"^([iіl|зчs])\.\s+(.*)$", re.IGNORECASE)
_OCR_SUBPARAGRAPH_RE = re.compile(r"^([iіl|зчs])\)\s+(.*)$", re.IGNORECASE)
_OCR_CLAUSE_SPLIT_RE = re.compile(
    r"(?=(?<!\w)[iIіІl|ЗзЧчSs][.)]\s)"
)
_PAGE_NUMBER_PREFIX_RE = re.compile(r"^\d{1,3}\s+(?=\d+\.\s)")
_SIGNATURE_SPLIT_RE = re.compile(
    r"(?=(?<!\w)(?:Губернатор|Временно исполняющий обязанности Губернатора|"
    r"Председатель Правительства)\b)",
    re.IGNORECASE,
)
_OCR_CLAUSE_NUMBERS: dict[str, str] = {
    "i": "1",
    "і": "1",
    "l": "1",
    "|": "1",
    "з": "3",
    "ч": "4",
    "s": "5",
}
_SUBPARAGRAPH_RE = re.compile(r"^(\d+)\)\s+(.*)$")
_ATTACHMENT_RE = re.compile(r"^приложение(?:\s+№?\s*\d+)?\b", re.IGNORECASE)
_SIGNATURE_RE = re.compile(
    r"^(губернатор|временно исполняющий обязанности губернатора|"
    r"и\.о\. губернатора|председатель правительства|вице-губернатор|подпись)\b",
    re.IGNORECASE,
)
_EXECUTOR_RE = re.compile(
    r"^(исполнитель|ответственный исполнитель)\b",
    re.IGNORECASE,
)
_EMBEDDED_BOUNDARY_RE = re.compile(
    r"(?=(?:\bот\s+\d{1,2}\s+[а-яё]+\s+\d{4})|"
    r"(?:\b(?:В соответствии|На основании|Руководствуясь|В целях|В связи|"
    r"Во исполнение)\b)|"
    r"(?:\b(?:Глава|Статья)\s+\d)|"
    r"(?:\bПриложение\b)|"
    r"(?:\bКалининград\b)|"
    r"(?:\b(?:Губернатор|Временно исполняющий обязанности Губернатора|"
    r"Председатель Правительства)\b)|"
    r"(?=\b\d+\.\s)|(?=\b\d+\)\s))",
    re.IGNORECASE,
)
_KIND_SPLIT_RE = re.compile(r"(?=\b(?:ПОСТАНОВЛЕНИЕ|РАСПОРЯЖЕНИЕ|УКАЗ)\b)")
_TITLE_SPLIT_RE = re.compile(
    r"(?=(?:\bОб\s+[А-ЯЁа-яё])|(?:\bО\s+[А-ЯЁа-яё]))"
)
_HEADING_PREFIX_RE = re.compile(r"^(глава|статья|раздел)$", re.IGNORECASE)

_PLURALS: dict[ActUnitKind, str] = {
    ActUnitKind.SECTION: "sections",
    ActUnitKind.CHAPTER: "chapters",
    ActUnitKind.ARTICLE: "articles",
    ActUnitKind.CLAUSE: "clauses",
    ActUnitKind.SUBCLAUSE: "subclauses",
    ActUnitKind.PARAGRAPH: "paragraphs",
    ActUnitKind.ATTACHMENT: "attachments",
}


class ActDocumentNormalizer:
    """Собирает ActDocument из страниц, сохраняя текст и иерархию."""

    _APPENDABLE: set[ActUnitKind] = {
        ActUnitKind.HEADER,
        ActUnitKind.TITLE,
        ActUnitKind.PREAMBLE,
        ActUnitKind.CLAUSE,
        ActUnitKind.SUBCLAUSE,
        ActUnitKind.PARAGRAPH,
        ActUnitKind.SIGNATURE,
        ActUnitKind.EXECUTOR,
    }

    def normalize(
        self,
        pages: list[str],
        *,
        source_file: str | None = None,
        source_hash: str | None = None,
        source_url: str | None = None,
        parse_quality: ParseQuality | None = None,
    ) -> ActDocument:
        """Строит нормализованный документ из текста страниц."""
        lines = self._split_lines(pages)
        if not lines:
            return ActDocument(
                metadata=ActMetadata(
                    source_file=source_file,
                    source_hash=source_hash,
                    source_url=source_url,
                ),
                parse_quality=self._quality(
                    pages,
                    parse_quality,
                    ["Документ не содержит текста"],
                ),
            )

        front = self._front_indices(lines)
        ids = count(1)
        units = self._front_units(lines, front, ids)
        units.extend(self._body_units(lines, front["body_start"] or 0, ids))
        self._assign_paths(units)
        self._assign_children(units)

        warnings: list[str] = []
        if self._normalize(" ".join(text for _, text in lines)) != self._normalize(
            " ".join(unit.text for unit in units)
        ):
            warnings.append("Не весь текст попал в units — проверьте нормализацию")

        return ActDocument(
            metadata=self._metadata(
                lines,
                front,
                source_file=source_file,
                source_hash=source_hash,
                source_url=source_url,
            ),
            units=units,
            attachments=self._attachments(units),
            parse_quality=self._quality(pages, parse_quality, warnings),
        )

    def _split_lines(self, pages: list[str]) -> list[tuple[int, str]]:
        lines: list[tuple[int, str]] = []
        for page_number, page_text in enumerate(pages, start=1):
            for raw_line in page_text.splitlines():
                for line in self._split_embedded(raw_line):
                    if line:
                        lines.append((page_number, line))
        return lines

    def _split_embedded(self, raw_line: str) -> list[str]:
        text = _PAGE_NUMBER_PREFIX_RE.sub("", raw_line.strip())
        if not text:
            return []
        signed_parts = [
            part.strip()
            for part in _SIGNATURE_SPLIT_RE.split(text)
            if part.strip()
        ]
        if len(text) < 200:
            return signed_parts

        parts: list[str] = []
        for signed_part in signed_parts:
            for block in _EMBEDDED_BOUNDARY_RE.split(signed_part):
                for kind_block in _KIND_SPLIT_RE.split(block):
                    for title_block in _TITLE_SPLIT_RE.split(kind_block):
                        parts.extend(_OCR_CLAUSE_SPLIT_RE.split(title_block))
        merged: list[str] = []
        for part in (item.strip() for item in parts if item.strip()):
            if merged and _HEADING_PREFIX_RE.match(merged[-1]):
                merged[-1] = f"{merged[-1]} {part}"
            else:
                merged.append(part)
        return merged

    def _front_indices(self, lines: list[tuple[int, str]]) -> dict[str, int | None]:
        kind = self._find_kind_index(lines)
        date = self._find_date_index(lines, kind)
        place = self._find_place_index(lines, date, kind)
        title_start, title_end = self._find_title_range(lines, kind, date, place)
        preamble_start, preamble_end = self._find_preamble_range(lines, title_end)

        if preamble_end is not None:
            body_start = preamble_end
        elif title_end is not None:
            body_start = title_end
        else:
            last = max(
                (index for index in (kind, date, place) if index is not None),
                default=-1,
            )
            body_start = last + 1

        return {
            "kind": kind,
            "date": date,
            "place": place,
            "title_start": title_start,
            "title_end": title_end,
            "preamble_start": preamble_start,
            "preamble_end": preamble_end,
            "body_start": body_start,
        }

    def _find_kind_index(self, lines: list[tuple[int, str]]) -> int | None:
        for index, (_, text) in enumerate(lines[:30]):
            normalized = self._normalize(text)
            if _KIND_RE.match(normalized):
                return index
        return None

    def _find_date_index(
        self,
        lines: list[tuple[int, str]],
        kind_index: int | None,
    ) -> int | None:
        start = kind_index if kind_index is not None else 0
        end = min(len(lines), start + 20)
        for index in range(start, end):
            normalized = self._normalize(lines[index][1])
            if self._is_front_non_date_line(normalized):
                continue
            if _DATE_LINE_RE.match(normalized) or _DATE_DOTTED_LINE_RE.match(
                normalized
            ):
                return index
        for index in range(start, end):
            text = lines[index][1]
            normalized = self._normalize(text)
            if self._is_front_non_date_line(normalized):
                continue
            if _DATE_RE.search(text) or _DATE_DOTTED_RE.search(text):
                return index
        return None

    def _is_front_non_date_line(self, normalized: str) -> bool:
        return bool(
            _PREAMBLE_RE.match(normalized)
            or _TITLE_START_RE.match(normalized)
            or _FORMULA_RE.search(normalized)
            or _CHAPTER_RE.match(normalized)
            or _ARTICLE_RE.match(normalized)
            or self._is_clause_start(normalized)
            or _ATTACHMENT_RE.match(normalized)
        )

    def _find_place_index(
        self,
        lines: list[tuple[int, str]],
        date_index: int | None,
        kind_index: int | None = None,
    ) -> int | None:
        start = (
            date_index
            if date_index is not None
            else (kind_index if kind_index is not None else 0)
        )
        for index in range(start + 1, min(len(lines), start + 7)):
            normalized = self._normalize(lines[index][1])
            if (
                _TITLE_START_RE.match(normalized)
                or _PREAMBLE_RE.match(normalized)
                or _FORMULA_RE.search(normalized)
                or _KIND_RE.match(normalized)
            ):
                return None
            if _NUMBER_RE.search(normalized):
                continue
            if not re.search(r"[а-яёa-z]", normalized):
                continue
            if len(normalized) <= 40:
                return index
        return None

    def _find_title_range(
        self,
        lines: list[tuple[int, str]],
        kind_index: int | None,
        date_index: int | None,
        place_index: int | None,
    ) -> tuple[int | None, int | None]:
        start_after = (
            max(
                (
                    index
                    for index in (kind_index, date_index, place_index)
                    if index is not None
                ),
                default=-1,
            )
            + 1
        )
        title_start: int | None = None
        for index in range(start_after, min(len(lines), start_after + 10)):
            normalized = self._normalize(lines[index][1])
            if _TITLE_START_RE.match(normalized):
                title_start = index
                break

        if title_start is None:
            for index in range(start_after, min(len(lines), start_after + 5)):
                normalized = self._normalize(lines[index][1])
                if (
                    not _PREAMBLE_RE.match(normalized)
                    and not _FORMULA_RE.search(normalized)
                    and not self._is_clause_start(normalized)
                    and not _CHAPTER_RE.match(normalized)
                ):
                    title_start = index
                    break

        if title_start is None:
            return None, None

        title_end: int | None = None
        for index in range(title_start + 1, min(len(lines), title_start + 12)):
            normalized = self._normalize(lines[index][1])
            if (
                _PREAMBLE_RE.match(normalized)
                or _FORMULA_RE.search(normalized)
                or self._is_clause_start(normalized)
                or _CHAPTER_RE.match(normalized)
                or _ATTACHMENT_RE.match(normalized)
            ):
                title_end = index
                break

        if title_end is None:
            title_end = min(len(lines), title_start + 1)
        return title_start, title_end

    def _find_preamble_range(
        self,
        lines: list[tuple[int, str]],
        title_end: int | None,
    ) -> tuple[int | None, int | None]:
        if title_end is None:
            return None, None

        preamble_start: int | None = None
        for index in range(title_end, min(len(lines), title_end + 20)):
            normalized = self._normalize(lines[index][1])
            if _PREAMBLE_RE.match(normalized) or _FORMULA_RE.search(normalized):
                preamble_start = index
                break

        if preamble_start is None:
            return None, None

        preamble_end: int | None = None
        for index in range(preamble_start, len(lines)):
            normalized = self._normalize(lines[index][1])
            if _FORMULA_RE.search(normalized):
                preamble_end = index + 1
                break
            if index > preamble_start and (
                self._is_clause_start(normalized)
                or _CHAPTER_RE.match(normalized)
                or _ATTACHMENT_RE.match(normalized)
            ):
                preamble_end = index
                break

        if preamble_end is None:
            preamble_end = len(lines)
        return preamble_start, preamble_end

    def _front_units(
        self,
        lines: list[tuple[int, str]],
        front: dict[str, int | None],
        ids: Iterator[int],
    ) -> list[ActUnit]:
        units: list[ActUnit] = []
        consumed: set[int] = set()

        header_end = min(
            (
                index
                for index in (
                    front["kind"],
                    front["date"],
                    front["title_start"],
                )
                if index is not None
            ),
            default=0,
        )
        if header_end > 0:
            units.append(
                self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.HEADER,
                    text=self._join_lines(lines, 0, header_end),
                    page=lines[0][0],
                    confidence=0.95,
                )
            )
            consumed.update(range(0, header_end))

        for key in ("kind", "date", "place"):
            index = front[key]
            if index is not None and index not in consumed:
                units.append(
                    self._make_unit(
                        ids=ids,
                        kind=ActUnitKind.OTHER,
                        text=lines[index][1],
                        page=lines[index][0],
                        confidence=0.9,
                    )
                )
                consumed.add(index)

        title_range = self._range(front["title_start"], front["title_end"], consumed)
        if title_range:
            units.append(
                self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.TITLE,
                    text=self._join_lines(lines, *title_range),
                    page=lines[title_range[0]][0],
                    confidence=0.9,
                )
            )
            consumed.update(range(*title_range))

        preamble_range = self._range(
            front["preamble_start"],
            front["preamble_end"],
            consumed,
        )
        if preamble_range:
            units.append(
                self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.PREAMBLE,
                    text=self._join_lines(lines, *preamble_range),
                    page=lines[preamble_range[0]][0],
                    confidence=0.9,
                )
            )
            consumed.update(range(*preamble_range))

        body_start = front["body_start"] or 0
        for index in range(body_start):
            if index in consumed:
                continue
            units.append(
                self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.PARAGRAPH,
                    text=lines[index][1],
                    page=lines[index][0],
                    confidence=0.7,
                )
            )
        return units

    def _body_units(
        self,
        lines: list[tuple[int, str]],
        start: int,
        ids: Iterator[int],
    ) -> list[ActUnit]:
        units: list[ActUnit] = []
        current_chapter_id: str | None = None
        current_article_id: str | None = None
        current_clause_id: str | None = None
        current_subclause_id: str | None = None
        current_attachment_id: str | None = None
        current_unit: ActUnit | None = None
        clause_numbers: dict[str | None, set[str]] = {}
        subclause_numbers: dict[str | None, set[str]] = {}

        for page, line in lines[start:]:
            normalized = self._normalize(line)
            if not normalized:
                continue

            if _ATTACHMENT_RE.match(normalized):
                unit = self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.ATTACHMENT,
                    text=line,
                    page=page,
                    confidence=0.9,
                )
                units.append(unit)
                current_attachment_id = unit.id
                current_chapter_id = None
                current_article_id = None
                current_clause_id = None
                current_subclause_id = None
                current_unit = unit
                continue

            if _SIGNATURE_RE.match(normalized):
                unit = self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.SIGNATURE,
                    text=line,
                    page=page,
                    parent_id=current_attachment_id,
                    confidence=0.9,
                )
                units.append(unit)
                current_unit = unit
                continue

            if _EXECUTOR_RE.match(normalized):
                unit = self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.EXECUTOR,
                    text=line,
                    page=page,
                    parent_id=current_attachment_id,
                    confidence=0.9,
                )
                units.append(unit)
                current_unit = unit
                continue

            chapter = _CHAPTER_RE.match(normalized)
            if chapter:
                unit = self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.CHAPTER,
                    number=chapter.group(1),
                    text=line,
                    page=page,
                    parent_id=current_attachment_id,
                    confidence=0.9,
                )
                units.append(unit)
                current_chapter_id = unit.id
                current_article_id = None
                current_clause_id = None
                current_subclause_id = None
                current_unit = unit
                continue

            article = _ARTICLE_RE.match(normalized)
            if article:
                unit = self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.ARTICLE,
                    number=article.group(1),
                    text=line,
                    page=page,
                    parent_id=current_chapter_id or current_attachment_id,
                    confidence=0.9,
                )
                units.append(unit)
                current_article_id = unit.id
                current_clause_id = None
                current_subclause_id = None
                current_unit = unit
                continue

            subclause = _SUBCLAUSE_RE.match(normalized)
            if subclause and not _DATE_DOTTED_START_RE.match(normalized):
                number = f"{subclause.group(1)}.{subclause.group(2)}"
                parent_id = (
                    current_clause_id
                    or current_article_id
                    or current_chapter_id
                    or current_attachment_id
                )
                used = subclause_numbers.setdefault(parent_id, set())
                if number in used:
                    unit = self._make_unit(
                        ids=ids,
                        kind=ActUnitKind.PARAGRAPH,
                        number=number,
                        text=line,
                        page=page,
                        parent_id=parent_id,
                        confidence=0.8,
                    )
                    units.append(unit)
                    current_unit = unit
                    continue
                used.add(number)
                unit = self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.SUBCLAUSE,
                    number=number,
                    text=line,
                    page=page,
                    parent_id=parent_id,
                    confidence=0.9,
                )
                units.append(unit)
                current_subclause_id = unit.id
                current_unit = unit
                continue

            clause = _CLAUSE_RE.match(normalized)
            ocr_clause = _OCR_CLAUSE_RE.match(normalized)
            if (clause or ocr_clause) and not _DATE_DOTTED_START_RE.match(
                normalized
            ):
                number = (
                    clause.group(1)
                    if clause
                    else self._ocr_clause_number(ocr_clause.group(1))
                )
                parent_id = (
                    current_article_id
                    or current_chapter_id
                    or current_attachment_id
                )
                used = clause_numbers.setdefault(parent_id, set())
                if number in used:
                    unit = self._make_unit(
                        ids=ids,
                        kind=ActUnitKind.PARAGRAPH,
                        number=number,
                        text=line,
                        page=page,
                        parent_id=parent_id,
                        confidence=0.8,
                    )
                    units.append(unit)
                    current_unit = unit
                    continue
                used.add(number)
                unit = self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.CLAUSE,
                    number=number,
                    text=line,
                    page=page,
                    parent_id=parent_id,
                    confidence=0.9,
                )
                units.append(unit)
                current_clause_id = unit.id
                current_subclause_id = None
                current_unit = unit
                continue

            subparagraph = _SUBPARAGRAPH_RE.match(normalized)
            ocr_subparagraph = _OCR_SUBPARAGRAPH_RE.match(normalized)
            if subparagraph or ocr_subparagraph:
                number = (
                    subparagraph.group(1)
                    if subparagraph
                    else self._ocr_clause_number(ocr_subparagraph.group(1))
                )
                unit = self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.PARAGRAPH,
                    number=number,
                    text=line,
                    page=page,
                    parent_id=(
                        current_subclause_id
                        or current_clause_id
                        or current_article_id
                        or current_chapter_id
                        or current_attachment_id
                    ),
                    confidence=0.85,
                )
                units.append(unit)
                current_unit = unit
                continue

            if current_unit is not None and current_unit.kind in self._APPENDABLE:
                self._append_text(current_unit, line, page)
            else:
                unit = self._make_unit(
                    ids=ids,
                    kind=ActUnitKind.PARAGRAPH,
                    text=line,
                    page=page,
                    parent_id=(
                        current_subclause_id
                        or current_clause_id
                        or current_article_id
                        or current_chapter_id
                        or current_attachment_id
                    ),
                    confidence=0.7,
                )
                units.append(unit)
                current_unit = unit

        return units

    def _is_clause_start(self, normalized: str) -> bool:
        return bool(
            _CLAUSE_RE.match(normalized) or _OCR_CLAUSE_RE.match(normalized)
        )

    def _kind_value(self, value: str) -> str:
        match = _KIND_RE.match(self._normalize(value))
        return match.group(1).upper() if match else value.strip()

    def _issuer_from_text(self, value: str) -> str | None:
        normalized = self._normalize(value)
        if "губернатор" in normalized and "калининградской" in normalized:
            return "Губернатор Калининградской области"
        if "правительство" in normalized and "калининградской" in normalized:
            return "Правительство Калининградской области"
        return None

    def _ocr_clause_number(self, value: str) -> str:
        return _OCR_CLAUSE_NUMBERS.get(value.casefold(), value)

    def _make_unit(
        self,
        *,
        ids: Iterator[int],
        kind: ActUnitKind,
        text: str,
        page: int,
        parent_id: str | None = None,
        number: str | None = None,
        confidence: float = 0.9,
    ) -> ActUnit:
        return ActUnit(
            id=f"unit-{next(ids)}",
            kind=kind,
            number=number,
            text=text,
            page_from=page,
            parent_id=parent_id,
            confidence=confidence,
        )

    def _append_text(self, unit: ActUnit, line: str, page: int) -> None:
        unit.text = f"{unit.text}\n{line}" if unit.text else line
        if page != unit.page_from:
            unit.page_to = page if unit.page_to is None else max(unit.page_to, page)

    def _assign_paths(self, units: list[ActUnit]) -> None:
        by_id = {unit.id: unit for unit in units}
        counters: dict[tuple[str | None, ActUnitKind], int] = {}
        used: set[str] = set()

        for unit in units:
            parent = by_id.get(unit.parent_id) if unit.parent_id else None
            if parent is None:
                path = self._root_path(unit, used)
                if path is None:
                    index = counters.get((None, unit.kind), 0)
                    counters[(None, unit.kind)] = index + 1
                    path = f"/{self._plural(unit.kind)}/{index}"
            else:
                index = counters.get((unit.parent_id, unit.kind), 0)
                counters[(unit.parent_id, unit.kind)] = index + 1
                path = f"{parent.path}/{self._plural(unit.kind)}/{index}"

            unit.path = path
            used.add(path)

    def _root_path(self, unit: ActUnit, used: set[str]) -> str | None:
        if unit.kind is ActUnitKind.HEADER:
            return "/header"
        if unit.kind is ActUnitKind.TITLE:
            return "/title"
        if unit.kind is ActUnitKind.PREAMBLE:
            return "/preamble"
        if unit.kind is ActUnitKind.SIGNATURE:
            return "/signature_block"
        if unit.kind is ActUnitKind.EXECUTOR:
            return "/executor"
        if unit.kind is ActUnitKind.OTHER:
            return self._root_other_path(unit, used)
        return None

    def _root_other_path(self, unit: ActUnit, used: set[str]) -> str | None:
        normalized = self._normalize(unit.text)
        if _KIND_RE.match(normalized) and "/kind" not in used:
            return "/kind"
        if (
            _DATE_RE.search(unit.text) or _DATE_DOTTED_RE.search(unit.text)
        ) and "/date" not in used:
            return "/date"
        if "калининград" in normalized and "/place" not in used:
            return "/place"
        return None

    def _plural(self, kind: ActUnitKind) -> str:
        return _PLURALS.get(kind, "items")

    def _assign_children(self, units: list[ActUnit]) -> None:
        by_id = {unit.id: unit for unit in units}
        for unit in units:
            if unit.parent_id and unit.parent_id in by_id:
                by_id[unit.parent_id].children_ids.append(unit.id)

    def _attachments(self, units: list[ActUnit]) -> list[ActAttachment]:
        return [
            ActAttachment(
                id=unit.id,
                kind="приложение",
                title=unit.text.split("\n", 1)[0],
                page_from=unit.page_from,
                page_to=unit.page_to,
                referenced_by_unit_ids=[],
            )
            for unit in units
            if unit.kind is ActUnitKind.ATTACHMENT
        ]

    def _metadata(
        self,
        lines: list[tuple[int, str]],
        front: dict[str, int | None],
        *,
        source_file: str | None,
        source_hash: str | None,
        source_url: str | None,
    ) -> ActMetadata:
        kind_index = front["kind"]
        date_index = front["date"]
        place_index = front["place"]
        title_range = self._range(
            front["title_start"],
            front["title_end"],
            set(),
        )
        preamble_range = self._range(
            front["preamble_start"],
            front["preamble_end"],
            set(),
        )

        header_end = min(
            (
                index
                for index in (kind_index, date_index, front["title_start"])
                if index is not None
            ),
            default=0,
        )
        issuer = self._join_lines(lines, 0, header_end) or None
        if issuer is None:
            for _, text in lines[:10]:
                issuer = self._issuer_from_text(text)
                if issuer is not None:
                    break

        document_date: str | None = None
        if date_index is not None:
            date_match = _DATE_RE.search(lines[date_index][1])
            if date_match is None:
                date_match = _DATE_DOTTED_RE.search(lines[date_index][1])
            document_date = date_match.group(1) if date_match else None

        registration_number: str | None = None
        search_from = max(0, (date_index or kind_index or 0) - 1)
        for index in range(search_from, min(len(lines), search_from + 4)):
            match = _NUMBER_RE.search(lines[index][1])
            if match:
                registration_number = match.group(1)
                break

        return ActMetadata(
            issuer=issuer,
            printed_kind=(
                self._kind_value(lines[kind_index][1])
                if kind_index is not None
                else None
            ),
            document_date=document_date,
            registration_number=registration_number,
            place=lines[place_index][1] if place_index is not None else None,
            title=(
                self._join_lines(lines, *title_range) if title_range else None
            ),
            preamble=(
                self._join_lines(lines, *preamble_range)
                if preamble_range
                else None
            ),
            source_file=source_file,
            source_hash=source_hash,
            source_url=source_url,
        )

    def _range(
        self,
        start: int | None,
        end: int | None,
        excluded: set[int],
    ) -> tuple[int, int] | None:
        if start is None or end is None or end <= start:
            return None
        indices = [index for index in range(start, end) if index not in excluded]
        if not indices:
            return None
        return indices[0], indices[-1] + 1

    def _join_lines(
        self,
        lines: list[tuple[int, str]],
        start: int,
        end: int,
    ) -> str:
        return "\n".join(text for _, text in lines[start:end])

    def _quality(
        self,
        pages: list[str],
        provided: ParseQuality | None,
        warnings: list[str],
    ) -> ParseQuality:
        if provided is not None:
            merged = list(dict.fromkeys([*provided.warnings, *warnings]))
            return provided.model_copy(update={"warnings": merged})

        total = len(pages)
        with_text = sum(1 for page in pages if page.strip())
        coverage = round(with_text / total, 4) if total else 0.0
        if coverage >= 0.8:
            status = ParseQualityStatus.OK
        elif coverage > 0:
            status = ParseQualityStatus.PARTIAL
        else:
            status = ParseQualityStatus.FAILED
        return ParseQuality(
            status=status,
            pages_total=total,
            pages_with_text=with_text,
            text_coverage=coverage,
            warnings=warnings,
        )

    def _normalize(self, value: str) -> str:
        text = value.casefold().replace("ё", "е")
        return re.sub(r"\s+", " ", text).strip()
