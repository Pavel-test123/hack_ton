"""Распознанный текст загруженного примера документа."""

from pydantic import BaseModel


class DraftExample(BaseModel):
    filename: str
    text: str
    chars: int
