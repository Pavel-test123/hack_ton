"""Виды структурных единиц нормализованного акта."""

from enum import StrEnum


class ActUnitKind(StrEnum):
    """Тип фрагмента документа, к которому можно привязать находку."""

    HEADER = "header"
    TITLE = "title"
    PREAMBLE = "preamble"
    SECTION = "section"
    CHAPTER = "chapter"
    ARTICLE = "article"
    CLAUSE = "clause"
    SUBCLAUSE = "subclause"
    PARAGRAPH = "paragraph"
    TABLE = "table"
    ATTACHMENT = "attachment"
    SIGNATURE = "signature"
    EXECUTOR = "executor"
    OTHER = "other"
