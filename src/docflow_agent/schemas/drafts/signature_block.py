"""Блок подписи."""

from pydantic import BaseModel


class SignatureBlock(BaseModel):
    """Должность и расшифровка подписи."""

    position: str | None = None
    name: str | None = None
    acting_authority_source: str | None = None
    signature_evidence: str | None = None
