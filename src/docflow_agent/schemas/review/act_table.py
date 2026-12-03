"""Таблица акта, сохранённая отдельно от текстовых единиц."""

from pydantic import BaseModel, Field


class ActTable(BaseModel):
    """Таблица с заголовком и строками; нужна для проверки чисел и сроков."""

    id: str = Field(min_length=1)
    unit_id: str | None = None
    caption: str | None = None
    page: int = Field(default=1, ge=1)
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
