"""Точка входа uvicorn."""

import uvicorn

from docflow_agent.core.config import get_settings
from docflow_agent.core.logger import setup_logging


def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    uvicorn.run(
        "docflow_agent.app:create_app",
        factory=True,
        host="0.0.0.0",
        port=8000,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
