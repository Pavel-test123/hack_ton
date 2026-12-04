"""Структура пресс-релиза по сгенерированному проекту акта."""

from pydantic import BaseModel, ConfigDict, Field

from .press_release_contacts import PressReleaseContacts
from .press_release_quote import PressReleaseQuote
from .press_release_tone import PressReleaseTone


class PressRelease(BaseModel):
    """Текст релиза, собранный только из фактов черновика."""

    model_config = ConfigDict(extra="ignore")

    tone: PressReleaseTone = PressReleaseTone.OFFICIAL
    headline: str = Field(min_length=1, max_length=300)
    lead: str = Field(min_length=1, max_length=2000)
    body: list[str] = Field(default_factory=list)
    key_facts: list[str] = Field(default_factory=list)
    quote: PressReleaseQuote | None = None
    contacts: PressReleaseContacts | None = None
    hashtags: list[str] = Field(default_factory=list)
    missing_info: list[str] = Field(default_factory=list)
