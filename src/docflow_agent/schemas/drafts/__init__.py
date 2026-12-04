"""Реэкспорт схем генерации документов."""

from .draft_answer_request import DraftAnswerRequest
from .draft_create_request import DraftCreateRequest
from .draft_document import DraftDocument
from .draft_list import DraftList
from .draft_profile import DraftProfile
from .draft_read import DraftRead
from .draft_revise_request import DraftReviseRequest
from .draft_type import DraftType
from .press_release import PressRelease
from .press_release_contacts import PressReleaseContacts
from .press_release_quote import PressReleaseQuote
from .press_release_read import PressReleaseRead
from .press_release_request import PressReleaseRequest
from .press_release_tone import PressReleaseTone

__all__ = [
    "DraftAnswerRequest",
    "DraftCreateRequest",
    "DraftDocument",
    "DraftList",
    "DraftProfile",
    "DraftRead",
    "DraftReviseRequest",
    "DraftType",
    "PressRelease",
    "PressReleaseContacts",
    "PressReleaseQuote",
    "PressReleaseRead",
    "PressReleaseRequest",
    "PressReleaseTone",
]
