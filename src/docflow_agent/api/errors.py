"""Обработчики исключений: домен → HTTP."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ..core.exceptions.base import AppError
from ..core.logger import get_logger

logger = get_logger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        logger.warning("Доменная ошибка %s: %s", exc.code, exc.message)
        return JSONResponse(status_code=exc.http_status, content=exc.as_dict())

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, _exc: Exception) -> JSONResponse:
        logger.exception("Необработанная ошибка")
        return JSONResponse(
            status_code=500,
            content={"code": "internal_error", "message": "Внутренняя ошибка сервера"},
        )
