"""Правовая ссылка, извлечённая из запроса."""

from pydantic import BaseModel


class LegalReference(BaseModel):
    """Реквизиты акта, который пользователь указал как основание."""

    act_type: str | None = None
    date: str | None = None
    number: str | None = None
    title: str | None = None
    raw: str | None = None
