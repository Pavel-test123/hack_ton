"""Схемы документа (реэкспорт для обратной совместимости)."""

from .document_detail import DocumentDetail
from .document_list import DocumentList
from .document_read import DocumentRead
from .sync_result import SyncResult

__all__ = ["DocumentDetail", "DocumentList", "DocumentRead", "SyncResult"]
