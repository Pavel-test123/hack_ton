const STATUS_LABELS = {
  open: "открыта",
  resolved: "решена",
};

const state = {
  token: localStorage.getItem("docflow_token") || "dev-token",
  documents: [],
  document: null,
  notes: [],
  notesTotal: 0,
  selection: null,
  search: "",
  filter: "",
};

const els = {
  token: document.getElementById("token"),
  refresh: document.getElementById("refresh"),
  search: document.getElementById("document-search"),
  documentList: document.getElementById("document-list"),
  documentTitle: document.getElementById("document-title"),
  documentMeta: document.getElementById("document-meta"),
  documentBadge: document.getElementById("document-badge"),
  documentText: document.getElementById("document-text"),
  noteForm: document.getElementById("note-form"),
  noteText: document.getElementById("note-text"),
  noteSubmit: document.getElementById("note-submit"),
  noteStatus: document.getElementById("note-status"),
  selectionPreview: document.getElementById("selection-preview"),
  selectionClear: document.getElementById("selection-clear"),
  notesList: document.getElementById("notes-list"),
  notesCount: document.getElementById("notes-count"),
  notesFilter: document.getElementById("notes-filter"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function setStatus(message, isError = false) {
  els.noteStatus.textContent = message;
  els.noteStatus.classList.toggle("error", isError);
}

async function api(path, options = {}) {
  const headers = { "X-API-Token": state.token, ...(options.headers || {}) };
  if (options.body) {
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response));
  }
  if (response.status === 204) {
    return null;
  }
  return response.json();
}

async function readErrorMessage(response) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail.map((item) => item.msg || "Ошибка").join("; ");
    }
    return `HTTP ${response.status}`;
  } catch {
    return `HTTP ${response.status}`;
  }
}

function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

async function loadDocuments() {
  els.documentList.innerHTML = '<div class="empty">Загружаю документы...</div>';
  try {
    const data = await api("/api/v1/documents?limit=200&offset=0");
    state.documents = data.items || [];
    renderDocuments();
    if (!state.document && state.documents.length) {
      await selectDocument(state.documents[0].id);
    }
  } catch (error) {
    els.documentList.innerHTML = `<div class="empty">Ошибка: ${escapeHtml(error.message)}</div>`;
  }
}

function renderDocuments() {
  const query = state.search.trim().toLowerCase();
  const items = state.documents.filter((item) => {
    if (!query) return true;
    return [item.title, item.number, item.authority, item.doc_type]
      .filter(Boolean)
      .some((value) => String(value).toLowerCase().includes(query));
  });
  if (!items.length) {
    els.documentList.innerHTML =
      '<div class="empty">Документы не найдены</div>';
    return;
  }
  els.documentList.innerHTML = items
    .map((item) => {
      const meta = [
        item.doc_type,
        item.number ? `№ ${item.number}` : null,
        item.document_date || item.publish_date,
        item.authority,
      ]
        .filter(Boolean)
        .join(" · ");
      return `
        <button class="document-item ${state.document?.id === item.id ? "active" : ""}"
                type="button" data-document-id="${escapeHtml(item.id)}">
          <span class="doc-title">${escapeHtml(item.title)}</span>
          <span class="doc-meta">${escapeHtml(meta || item.source || "")}</span>
        </button>`;
    })
    .join("");
}

async function selectDocument(documentId) {
  try {
    const document = await api(`/api/v1/documents/${documentId}`);
    state.document = document;
    state.selection = null;
    window.getSelection()?.removeAllRanges();
    renderDocumentHeader();
    els.documentText.textContent = document.text || "";
    renderSelection();
    renderDocuments();
    await loadNotes();
  } catch (error) {
    setStatus(`Ошибка загрузки документа: ${error.message}`, true);
  }
}

function renderDocumentHeader() {
  const document = state.document;
  if (!document) {
    els.documentTitle.textContent = "Выберите документ";
    els.documentMeta.textContent = "Слева — документы, которые уже распознаны.";
    els.documentBadge.hidden = true;
    return;
  }
  els.documentTitle.textContent = document.title || "Без названия";
  const meta = [
    document.doc_type,
    document.number ? `№ ${document.number}` : null,
    document.document_date || document.publish_date,
    document.authority,
    document.region,
  ]
    .filter(Boolean)
    .join(" · ");
  const textInfo = document.text
    ? `${document.text.length.toLocaleString("ru-RU")} символов текста`
    : "нет распознанного текста";
  els.documentMeta.textContent = `${meta || "Реквизиты не указаны"} · ${textInfo}`;
  if (document.importance) {
    els.documentBadge.hidden = false;
    els.documentBadge.textContent = document.importance;
    els.documentBadge.className = `badge ${document.importance}`;
  } else {
    els.documentBadge.hidden = true;
  }
}

function captureSelection() {
  if (!state.document) return;
  const pre = els.documentText;
  const selection = window.getSelection();
  if (!selection || selection.rangeCount === 0 || selection.isCollapsed) {
    return;
  }
  const range = selection.getRangeAt(0);
  if (!pre.contains(range.commonAncestorContainer)) {
    return;
  }

  const startRange = document.createRange();
  startRange.selectNodeContents(pre);
  startRange.setEnd(range.startContainer, range.startOffset);
  const endRange = document.createRange();
  endRange.selectNodeContents(pre);
  endRange.setEnd(range.endContainer, range.endOffset);

  let start = startRange.toString().length;
  let end = endRange.toString().length;
  if (end <= start) return;

  const text = pre.textContent || "";
  let quote = text.slice(start, end);
  const leading = quote.length - quote.trimStart().length;
  const trailing = quote.length - quote.trimEnd().length;
  start += leading;
  end -= trailing;
  quote = text.slice(start, end);
  if (!quote.trim()) return;

  state.selection = { quote, startOffset: start, endOffset: end };
  renderSelection();
}

function renderSelection() {
  if (!state.selection) {
    els.selectionPreview.classList.remove("has-selection");
    els.selectionPreview.textContent =
      "Фрагмент не выбран — заметка будет ко всему документу.";
    return;
  }
  els.selectionPreview.classList.add("has-selection");
  els.selectionPreview.textContent = `Выбран фрагмент (${state.selection.quote.length} символов):\n${state.selection.quote}`;
}

function clearSelection() {
  state.selection = null;
  window.getSelection()?.removeAllRanges();
  renderSelection();
}

async function submitNote(event) {
  event.preventDefault();
  const text = els.noteText.value.trim();
  if (!state.document) {
    setStatus("Сначала выберите документ", true);
    return;
  }
  if (!text) {
    setStatus("Введите текст заметки", true);
    return;
  }

  const payload = { text };
  if (state.selection) {
    payload.quote = state.selection.quote;
    payload.start_offset = state.selection.startOffset;
    payload.end_offset = state.selection.endOffset;
  }

  els.noteSubmit.disabled = true;
  setStatus("Сохраняю...");
  try {
    await api(`/api/v1/documents/${state.document.id}/notes`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    els.noteText.value = "";
    clearSelection();
    setStatus("Заметка добавлена");
    await loadNotes();
  } catch (error) {
    setStatus(`Ошибка: ${error.message}`, true);
  } finally {
    els.noteSubmit.disabled = false;
  }
}

async function loadNotes() {
  if (!state.document) return;
  els.notesList.innerHTML = '<div class="empty">Загружаю заметки...</div>';
  try {
    const params = new URLSearchParams({ limit: "500", offset: "0" });
    if (state.filter) params.set("status", state.filter);
    const data = await api(
      `/api/v1/documents/${state.document.id}/notes?${params.toString()}`,
    );
    state.notes = data.items || [];
    state.notesTotal = data.total || 0;
    renderNotes();
  } catch (error) {
    els.notesList.innerHTML = `<div class="empty">Ошибка: ${escapeHtml(error.message)}</div>`;
  }
}

function renderNotes() {
  els.notesCount.textContent = `всего: ${state.notesTotal}`;
  if (!state.notes.length) {
    els.notesList.innerHTML =
      '<div class="empty">Заметок пока нет. Выделите текст и добавьте первую.</div>';
    return;
  }
  els.notesList.innerHTML = state.notes
    .map((note) => {
      const label = STATUS_LABELS[note.status] || note.status;
      const toggleLabel =
        note.status === "open" ? "Решить" : "Вернуть в работу";
      const anchor = note.page ? ` · стр. ${note.page}` : "";
      return `
        <article class="note-card ${escapeHtml(note.status)}">
          ${note.quote ? `<blockquote>${escapeHtml(note.quote)}</blockquote>` : ""}
          <p class="note-text">${escapeHtml(note.text)}</p>
          <div class="note-meta">
            <span>${escapeHtml(note.author)}</span>
            <span>·</span>
            <time>${escapeHtml(formatDate(note.created_at))}</time>
            <span>·</span>
            <span class="badge ${note.status === "resolved" ? "informational" : "important"}">${escapeHtml(label)}</span>
            ${anchor ? `<span>${escapeHtml(anchor)}</span>` : ""}
          </div>
          <div class="note-actions">
            <button class="btn" type="button" data-action="toggle" data-note-id="${escapeHtml(note.id)}">${escapeHtml(toggleLabel)}</button>
            <button class="btn" type="button" data-action="delete" data-note-id="${escapeHtml(note.id)}">Удалить</button>
          </div>
        </article>`;
    })
    .join("");
}

async function toggleNote(noteId, status) {
  await api(`/api/v1/documents/${state.document.id}/notes/${noteId}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
  await loadNotes();
}

async function deleteNote(noteId) {
  if (!window.confirm("Удалить заметку?")) return;
  await api(`/api/v1/documents/${state.document.id}/notes/${noteId}`, {
    method: "DELETE",
  });
  await loadNotes();
}

els.token.value = state.token;
els.token.addEventListener("input", () => {
  state.token = els.token.value.trim();
  localStorage.setItem("docflow_token", state.token);
});
els.token.addEventListener("change", () => loadDocuments());
els.refresh.addEventListener("click", () => loadDocuments());
els.search.addEventListener("input", () => {
  state.search = els.search.value;
  renderDocuments();
});
els.notesFilter.addEventListener("change", () => {
  state.filter = els.notesFilter.value;
  loadNotes();
});
els.documentList.addEventListener("click", (event) => {
  const button = event.target.closest("[data-document-id]");
  if (button) selectDocument(button.dataset.documentId);
});
els.documentText.addEventListener("mouseup", captureSelection);
els.documentText.addEventListener("keyup", captureSelection);
els.selectionClear.addEventListener("click", clearSelection);
els.noteForm.addEventListener("submit", submitNote);
els.notesList.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-note-id]");
  if (!button || !state.document) return;
  const note = state.notes.find((item) => item.id === button.dataset.noteId);
  if (!note) return;
  button.disabled = true;
  try {
    if (button.dataset.action === "toggle") {
      await toggleNote(note.id, note.status === "open" ? "resolved" : "open");
    } else if (button.dataset.action === "delete") {
      await deleteNote(note.id);
    }
  } catch (error) {
    setStatus(`Ошибка: ${error.message}`, true);
  } finally {
    button.disabled = false;
  }
});

loadDocuments();
