"""Ошибки доступа (реэкспорт)."""

from .access_denied import AccessDenied
from .unauthorized import Unauthorized

__all__ = ["AccessDenied", "Unauthorized"]
