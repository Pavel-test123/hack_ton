"""Сохранённый файл документа."""

from pydantic import BaseModel


class StoredFile(BaseModel):
    path: str
    sha256: str
    size: int
