"""Цитата в пресс-релизе."""

from pydantic import BaseModel, ConfigDict, Field


class PressReleaseQuote(BaseModel):
    """Прямая речь подписанта, если она есть в исходном черновике."""

    model_config = ConfigDict(extra="ignore")

    author: str | None = Field(default=None, max_length=255)
    position: str | None = Field(default=None, max_length=512)
    text: str = Field(min_length=1, max_length=4000)
