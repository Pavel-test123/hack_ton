"""Настройки приложения.

Все значения читаются из переменных окружения / .env.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            ".env",
            "env/docflow-agent.env",
            "../env/docflow-agent.env",
            "env/llm.env",
            "../env/llm.env",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Приложение ---
    app_name: str = "docflow-agent"
    environment: str = "local"
    debug: bool = False
    log_level: str = "INFO"
    api_token: str | None = None

    # --- PostgreSQL (полнотекстовый поиск и метаданные) ---
    database_url: str = (
        "postgresql+asyncpg://docflow:docflow@localhost:5434/docflow_fts"
    )
    auto_create_tables: bool = True

    # --- PostgreSQL + pgvector (эмбеддинги, следующий этап) ---
    vector_database_url: str = (
        "postgresql+asyncpg://docflow:docflow@localhost:5433/docflow_vector"
    )

    # --- Файловое хранилище оригиналов ---
    storage_dir: Path = Field(default=Path("data/originals"))

    # --- Сгенерированные проекты актов ---
    draft_storage_dir: Path = Field(default=Path("data/generated"))
    draft_font_path: str | None = None

    # --- Оригиналы проверяемых PDF и исправленные версии ---
    review_storage_dir: Path = Field(default=Path("data/reviews"))

    # --- Срок хранения отчётов и черновиков ---
    retention_enabled: bool = True
    review_retention_days: int = 90
    draft_retention_days: int = 90
    retention_check_interval_seconds: int = 86_400

    # --- Парсер pravo.gov.ru ---
    pravo_base_url: str = "http://publication.pravo.gov.ru"
    pravo_blocks: str = "region39,government"
    pravo_region_name: str = "Калининградская область"
    sync_interval_seconds: int = 3600
    sync_lookback_days: int = 2
    sync_max_pages: int = 20
    sync_max_documents_per_run: int = 200
    timezone: str = "Europe/Moscow"

    # --- Парсер government.ru ---
    govru_enabled: bool = True
    govru_rss_url: str = "https://government.ru/docs/rss/"

    # --- HTTP ---
    http_timeout_seconds: float = 30.0
    http_rate_limit_rps: float = 2.0
    user_agent: str = (
        "DocFlowAgent/0.1 (+https://github.com/docflow-agent; "
        "hackathon document assistant)"
    )
    max_download_bytes: int = 50 * 1024 * 1024

    # --- OCR сканированных PDF ---
    ocr_enabled: bool = True
    ocr_lang: str = "rus+eng"
    ocr_dpi: int = 200
    ocr_max_pages: int = 0

    # --- Анализ документов: важность и сводка ---
    analysis_enabled: bool = True
    analysis_max_text_chars: int = 120000
    summary_max_sentences: int = 5
    summary_max_chars: int = 1200

    # --- Вопросы ИИ-агента о документе ---
    qa_max_text_chars: int = 60000

    # --- LLM (OpenAI-совместимый API) ---
    # По умолчанию выключен: работает детерминированный алгоритм без сети.
    llm_enabled: bool = False
    llm_base_url: str = "https://api.deepseek.com"
    llm_api_key: str | None = None
    llm_model: str = "deepseek-flash"
    llm_timeout_seconds: float = 120.0
    llm_temperature: float = 0.1

    @property
    def pravo_block_list(self) -> list[str]:
        return [block.strip() for block in self.pravo_blocks.split(",") if block.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in {"prod", "production"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
