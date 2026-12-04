"""Запрос на подготовку пресс-релиза."""

from pydantic import BaseModel, Field

from .press_release_tone import PressReleaseTone


class PressReleaseRequest(BaseModel):
    """Тон релиза и необязательные пожелания пользователя."""

    tone: PressReleaseTone = PressReleaseTone.OFFICIAL
    instruction: str | None = Field(
        default=None,
        max_length=5000,
        description="Пожелания к содержанию или стилю релиза.",
    )
