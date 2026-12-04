"""Полная структура проекта правового акта."""

from pydantic import BaseModel, ConfigDict, Field

from .amendment import Amendment
from .attachment import Attachment
from .clause import Clause
from .draft_type import DraftType
from .executor import Executor
from .explanatory_note import ExplanatoryNote
from .legal_base import LegalBase
from .legal_context import LegalContext
from .missing_field import MissingField
from .review_flag import ReviewFlag
from .signature_block import SignatureBlock
from .source_fact import SourceFact


class DraftDocument(BaseModel):
    """JSON проекта акта, соответствующий шаблону профиля."""

    model_config = ConfigDict(extra="ignore")

    schema_version: str = "0.1.0"
    stage: str = "draft"
    document_type: DraftType
    draft_year: int
    issuer: str
    place: str = "Калининград"
    document_date: str | None = None
    registration_number: str | None = None
    title: str | None = None
    preamble: str | None = None
    validity_term: str | None = None
    input_preamble: str | None = None
    input_body: str | None = None
    input_conclusion: str | None = None
    input_validity_term: str | None = None
    legal_bases: list[LegalBase] = Field(default_factory=list)
    clauses: list[Clause] = Field(default_factory=list)
    attachments: list[Attachment] = Field(default_factory=list)
    amendments: list[Amendment] = Field(default_factory=list)
    signature_block: SignatureBlock = Field(default_factory=SignatureBlock)
    executor: Executor = Field(default_factory=Executor)
    explanatory_note: ExplanatoryNote = Field(default_factory=ExplanatoryNote)
    source_facts: list[SourceFact] = Field(default_factory=list)
    missing_fields: list[MissingField] = Field(default_factory=list)
    review_flags: list[ReviewFlag] = Field(default_factory=list)
    legal_context: LegalContext | None = None
