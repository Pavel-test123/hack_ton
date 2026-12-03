"""Базовые исключения приложения."""

from typing import Any


class AppError(Exception):
    """Базовое доменное исключение."""

    code: str = "app_error"
    http_status: int = 500
    message: str = "Внутренняя ошибка приложения"

    def __init__(
        self,
        message: str | None = None,
        *,
        details: object | None = None,
    ) -> None:
        self.message = message or self.message
        self.details = details
        super().__init__(self.message)

    def as_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.details is not None:
            payload["details"] = self.details
        return payload
