"""HTTP API документов."""

from datetime import date
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from fastapi.responses import FileResponse

from ..api.depends import (
    get_analysis_use_case,
    get_ask_document_use_case,
    get_current_user,
    get_document_note_repository,
    get_ingest_basis_document_use_case,
    get_repository,
    get_scheduler,
    get_settings_dep,
)
from ..core.config import Settings
from ..core.exceptions.documents import DocumentNotFound
from ..core.scheduler import PeriodicSyncScheduler
from ..domain.analysis.importance_level import ImportanceLevel
from ..domain.analysis.importance_type import ImportanceType
from ..domain.use_cases.analysis_stats import AnalysisStats
from ..domain.use_cases.analyze_document import AnalyzeDocumentUseCase
from ..domain.use_cases.ask_documents import AskDocumentUseCase
from ..domain.use_cases.ingest_basis_document import IngestBasisDocumentUseCase
from ..domain.use_cases.sync_stats import SyncStats
from ..infrastructure.postgres.repositories.document_note_repository import (
    DocumentNoteRepository,
)
from ..infrastructure.postgres.repositories.document_repository import DocumentRepository
from ..schemas.document import (
    DocumentDetail,
    DocumentList,
    DocumentRead,
    DocumentTextUpdate,
)
from ..schemas.document_answer import DocumentAnswer
from ..schemas.document_note import DocumentNote
from ..schemas.document_note_create import DocumentNoteCreate
from ..schemas.document_note_status import DocumentNoteStatus
from ..schemas.document_note_update import DocumentNoteUpdate
from ..schemas.document_notes import DocumentNotes
from ..schemas.document_question import DocumentQuestion

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


@router.get("", response_model=DocumentList)
async def list_documents(
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    source: str | None = None,
    region: str | None = None,
    importance: ImportanceLevel | None = None,
    importance_type: ImportanceType | None = None,
    q: Annotated[str | None, Query(max_length=500)] = None,
    authority: Annotated[str | None, Query(max_length=512)] = None,
    analysis_status: Annotated[str | None, Query(max_length=32)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> DocumentList:
    documents, total = await repo.list(
        limit=limit,
        offset=offset,
        source=source,
        region=region,
        importance=importance.value if importance else None,
        importance_type=importance_type.value if importance_type else None,
        query=q,
        authority=authority,
        analysis_status=analysis_status,
        date_from=date_from,
        date_to=date_to,
    )
    return DocumentList(items=documents, total=total, limit=limit, offset=offset)


@router.get("/stats")
async def document_stats(
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> dict[str, int]:
    return await repo.statistics()


@router.post("/upload", response_model=DocumentRead)
async def upload_document(
    file: Annotated[UploadFile, File(...)],
    use_case: Annotated[
        IngestBasisDocumentUseCase,
        Depends(get_ingest_basis_document_use_case),
    ],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DocumentRead:
    """Загружает документ пользователя в общую библиотеку."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Не указано имя файла")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Пустой файл")
    if len(data) > settings.max_download_bytes:
        raise HTTPException(
            status_code=413,
            detail="Документ превышает допустимый размер",
        )
    return await use_case.execute(data, file.filename)


@router.get("/notes/ui", include_in_schema=False)
async def notes_ui() -> FileResponse:
    path = Path(__file__).resolve().parent.parent / "static" / "notes.html"
    return FileResponse(path)


def _resolve_anchor(
    document_text: str,
    payload: DocumentNoteCreate,
) -> tuple[str | None, int | None, int | None]:
    quote = payload.quote.strip() if payload.quote else None
    start = payload.start_offset
    end = payload.end_offset

    if (start is None) != (end is None):
        raise HTTPException(
            status_code=422,
            detail="start_offset и end_offset нужно передавать вместе",
        )

    if start is not None and end is not None:
        if not document_text:
            raise HTTPException(
                status_code=422,
                detail="У документа нет распознанного текста для привязки",
            )
        if end <= start:
            raise HTTPException(
                status_code=422,
                detail="end_offset должен быть больше start_offset",
            )
        if end > len(document_text):
            raise HTTPException(
                status_code=422,
                detail="Фрагмент выходит за границы текста документа",
            )
        fragment = document_text[start:end]
        if quote is None:
            quote = fragment
        elif fragment != quote:
            raise HTTPException(
                status_code=422,
                detail="Цитата не совпадает с текстом по указанным смещениям",
            )
        return quote, start, end

    if quote:
        if not document_text:
            raise HTTPException(
                status_code=422,
                detail="У документа нет распознанного текста для привязки",
            )
        start = document_text.find(quote)
        if start < 0:
            raise HTTPException(
                status_code=422,
                detail="Цитата не найдена в тексте документа",
            )
        return quote, start, start + len(quote)

    return None, None, None


@router.get("/{document_id}/notes", response_model=DocumentNotes)
async def list_document_notes(
    document_id: UUID,
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    notes: Annotated[
        DocumentNoteRepository, Depends(get_document_note_repository)
    ],
    _user: Annotated[str, Depends(get_current_user)],
    status: Annotated[DocumentNoteStatus | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentNotes:
    document = await repo.get(document_id)
    if document is None:
        raise DocumentNotFound()
    items, total = await notes.list(
        document_id,
        status=status.value if status is not None else None,
        limit=limit,
        offset=offset,
    )
    return DocumentNotes(
        items=[DocumentNote.model_validate(item) for item in items],
        total=total,
    )


@router.post("/{document_id}/notes", response_model=DocumentNote)
async def create_document_note(
    document_id: UUID,
    request: DocumentNoteCreate,
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    notes: Annotated[
        DocumentNoteRepository, Depends(get_document_note_repository)
    ],
    user: Annotated[str, Depends(get_current_user)],
) -> DocumentNote:
    document = await repo.get(document_id)
    if document is None:
        raise DocumentNotFound()

    text = request.text.strip()
    if not text:
        raise HTTPException(
            status_code=422,
            detail="Текст заметки не может быть пустым",
        )

    quote, start, end = _resolve_anchor(document.text or "", request)
    note = await notes.create(
        document_id=document_id,
        author=user,
        text=text,
        quote=quote,
        start_offset=start,
        end_offset=end,
        page=request.page,
    )
    return DocumentNote.model_validate(note)


@router.patch("/{document_id}/notes/{note_id}", response_model=DocumentNote)
async def update_document_note(
    document_id: UUID,
    note_id: UUID,
    request: DocumentNoteUpdate,
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    notes: Annotated[
        DocumentNoteRepository, Depends(get_document_note_repository)
    ],
    _user: Annotated[str, Depends(get_current_user)],
) -> DocumentNote:
    document = await repo.get(document_id)
    if document is None:
        raise DocumentNotFound()

    text = request.text.strip() if request.text is not None else None
    if text is not None and not text:
        raise HTTPException(
            status_code=422,
            detail="Текст заметки не может быть пустым",
        )

    note = await notes.update(
        document_id,
        note_id,
        text=text,
        status=request.status.value if request.status is not None else None,
    )
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return DocumentNote.model_validate(note)


@router.delete("/{document_id}/notes/{note_id}", status_code=204)
async def delete_document_note(
    document_id: UUID,
    note_id: UUID,
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    notes: Annotated[
        DocumentNoteRepository, Depends(get_document_note_repository)
    ],
    _user: Annotated[str, Depends(get_current_user)],
) -> Response:
    document = await repo.get(document_id)
    if document is None:
        raise DocumentNotFound()
    if not await notes.delete(document_id, note_id):
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return Response(status_code=204)


@router.post("/analyze-pending", response_model=AnalysisStats)
async def analyze_pending_documents(
    use_case: Annotated[AnalyzeDocumentUseCase, Depends(get_analysis_use_case)],
    _user: Annotated[str, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    force: Annotated[bool, Query()] = False,
) -> AnalysisStats:
    return await use_case.analyze_pending(limit=limit, force=force)


@router.post("/{document_id}/ask", response_model=DocumentAnswer)
async def ask_document(
    document_id: UUID,
    request: DocumentQuestion,
    use_case: Annotated[AskDocumentUseCase, Depends(get_ask_document_use_case)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DocumentAnswer:
    answer = await use_case.ask(
        document_id=document_id,
        question=request.question.strip(),
        history=request.history,
    )
    if answer is None:
        raise DocumentNotFound()
    return answer


@router.post("/{document_id}/analyze", response_model=DocumentDetail)
async def analyze_document(
    document_id: UUID,
    use_case: Annotated[AnalyzeDocumentUseCase, Depends(get_analysis_use_case)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DocumentDetail:
    document = await use_case.analyze(document_id)
    if document is None:
        raise DocumentNotFound()
    return DocumentDetail.model_validate(document)


@router.patch("/{document_id}/text", response_model=DocumentDetail)
async def update_document_text(
    document_id: UUID,
    request: DocumentTextUpdate,
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DocumentDetail:
    document = await repo.update_text(document_id, request.text)
    if document is None:
        raise DocumentNotFound()
    return DocumentDetail.model_validate(document)


@router.get("/{document_id}/file")
async def download_document_file(
    document_id: UUID,
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> FileResponse:
    document = await repo.get(document_id)
    if document is None or not document.file_path:
        raise DocumentNotFound()
    path = Path(document.file_path)
    if not path.exists():
        raise DocumentNotFound()
    filename = str(document.raw_meta.get("filename") or path.name)
    return FileResponse(
        path=path,
        media_type=document.mime_type or "application/octet-stream",
        filename=filename,
    )


@router.get("/{document_id}", response_model=DocumentDetail)
async def get_document(
    document_id: UUID,
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DocumentDetail:
    document = await repo.get(document_id)
    if document is None:
        raise DocumentNotFound()
    return DocumentDetail.model_validate(document)


@router.post("/sync", response_model=SyncStats)
async def sync_documents(
    scheduler: Annotated[PeriodicSyncScheduler, Depends(get_scheduler)],
    _user: Annotated[str, Depends(get_current_user)],
) -> SyncStats:
    return await scheduler.trigger()
