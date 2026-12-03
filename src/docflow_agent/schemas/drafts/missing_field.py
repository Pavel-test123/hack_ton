"""Недостающее поле и вопрос пользователю."""

from pydantic import BaseModel


class MissingField(BaseModel):
    """JSON Pointer поля, которое нужно уточнить у пользователя."""

    path: str
    question: str
    blocks_review: bool = True
