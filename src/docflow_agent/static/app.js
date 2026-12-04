const IMPORTANCE_LABELS = {
  critical: "Критическая",
  important: "Важная",
  informational: "Информационная",
};

const TYPE_LABELS = {
  strategic: "Стратегический",
  normative: "Нормативный",
  financial: "Финансовый",
  social: "Социальный",
  organizational: "Организационный",
  personnel: "Кадровый",
  operational: "Операционный",
  informational: "Информационный",
  technical: "Технический",
  other: "Иной",
};

const state = {
  documents: [],
  token: localStorage.getItem("docflow_token") || "dev-token",
  loading: false,
  page: 1,
  pageSize: 20,
  total: 0,
  stats: null,
  editing: null,
  ws: null,
  wsConnected: false,
  aiDocumentId: null,
  aiDocumentTitle: "",
  aiMessages: [],
  aiSuggestions: [],
  aiBusy: false,
};

const els = {
  token: document.getElementById("token"),
  refresh: document.getElementById("refresh"),
  sync: document.getElementById("sync"),
  analyze: document.getElementById("analyze"),
  search: document.getElementById("search"),
  importance: document.getElementById("importance"),
  type: document.getElementById("type"),
  source: document.getElementById("source"),
  analysisStatus: document.getElementById("analysis-status"),
  dateFrom: document.getElementById("date-from"),
  dateTo: document.getElementById("date-to"),
  reanalyze: document.getElementById("reanalyze"),
  stats: document.getElementById("stats"),
  status: document.getElementById("status"),
  list: document.getElementById("list"),
  prevPage: document.getElementById("prev-page"),
  nextPage: document.getElementById("next-page"),
  pageInfo: document.getElementById("page-info"),
  pagination: document.getElementById("pagination"),
  editor: document.getElementById("text-editor"),
  editorTitle: document.getElementById("editor-title"),
  editorText: document.getElementById("editor-text"),
  editorStatus: document.getElementById("editor-status"),
  editorSave: document.getElementById("editor-save"),
  editorCancel: document.getElementById("editor-cancel"),
  editorClose: document.getElementById("editor-close"),
  wsStatus: document.getElementById("ws-status"),
  wsConnect: document.getElementById("ws-connect"),
  wsClear: document.getElementById("ws-clear"),
  wsLog: document.getElementById("ws-log"),
  aiPanel: document.getElementById("ai-panel"),
  aiDocument: document.getElementById("ai-document"),
  aiDocumentHint: document.getElementById("ai-document-hint"),
  aiMessages: document.getElementById("ai-messages"),
  aiSuggestions: document.getElementById("ai-suggestions"),
  aiForm: document.getElementById("ai-form"),
  aiInput: document.getElementById("ai-input"),
  aiSend: document.getElementById("ai-send"),
  aiStatus: document.getElementById("ai-status"),
  aiReset: document.getElementById("ai-reset"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("ru-RU");
}

function setStatus(message, isError = false) {
  els.status.textContent = message;
  els.status.classList.toggle("error", isError);
}

function setBusy(busy) {
  state.loading = busy;
  for (const button of [els.refresh, els.sync, els.analyze, els.reanalyze]) {
    button.disabled = busy;
  }
}

function setWsStatus(text, mode) {
  els.wsStatus.textContent = text;
  els.wsStatus.className = `ws-status ${mode}`;
}

function logWs(message) {
  const time = new Date().toLocaleTimeString("ru-RU");
  els.wsLog.textContent += `[${time}] ${message}\n`;
  const lines = els.wsLog.textContent.split("\n");
  if (lines.length > 80) {
    els.wsLog.textContent = lines.slice(-80).join("\n");
  }
  els.wsLog.scrollTop = els.wsLog.scrollHeight;
}

function setAiStatus(message, isError = false) {
  els.aiStatus.textContent = message;
  els.aiStatus.classList.toggle("error", isError);
}

function renderAiDocumentOptions() {
  const options = ['<option value="">— выберите документ —</option>'];
  for (const doc of state.documents) {
    options.push(
      `<option value="${escapeHtml(doc.id)}" data-title="${escapeHtml(doc.title)}">` +
        `${escapeHtml(doc.title)}</option>`
    );
  }
  const selectedExists = state.documents.some(
    (doc) => doc.id === state.aiDocumentId
  );
  if (state.aiDocumentId && !selectedExists) {
    options.push(
      `<option value="${escapeHtml(state.aiDocumentId)}" ` +
        `data-title="${escapeHtml(state.aiDocumentTitle)}">` +
        `${escapeHtml(state.aiDocumentTitle || "Выбранный документ")}</option>`
    );
  }
  els.aiDocument.innerHTML = options.join("");
  els.aiDocument.value = state.aiDocumentId || "";
}

function renderAiMessages() {
  els.aiMessages.innerHTML = state.aiMessages
    .map((message) => {
      if (message.role === "system") {
        return `<div class="ai-message system">${escapeHtml(message.content)}</div>`;
      }
      if (message.pending) {
        return `
          <div class="ai-message assistant pending">
            <div class="ai-message-head"><span>ИИ-агент</span></div>
            <div class="ai-text">Подбираю ответ по документу…</div>
          </div>`;
      }
      const method =
        message.role === "assistant" && message.method
          ? `<span class="ai-method">${
              message.method === "llm" ? "LLM" : "по тексту документа"
            }</span>`
          : "";
      const quotes = (message.quotes || [])
        .map((quote) => `<blockquote>${escapeHtml(quote)}</blockquote>`)
        .join("");
      return `
        <div class="ai-message ${message.role}${message.error ? " error" : ""}">
          <div class="ai-message-head">
            <span>${message.role === "user" ? "Вы" : "ИИ-агент"}</span>
            ${method}
          </div>
          <div class="ai-text">${escapeHtml(message.content).replace(
            /\n/g,
            "<br>"
          )}</div>
          ${quotes ? `<div class="ai-quotes">${quotes}</div>` : ""}
        </div>`;
    })
    .join("");
  els.aiMessages.scrollTop = els.aiMessages.scrollHeight;
}

function renderAiSuggestions() {
  els.aiSuggestions.innerHTML = state.aiSuggestions
    .map(
      (question) =>
        `<button class="ai-chip" type="button">${escapeHtml(question)}</button>`
    )
    .join("");
  for (const chip of els.aiSuggestions.querySelectorAll(".ai-chip")) {
    chip.addEventListener("click", () => askAi(chip.textContent));
  }
}

function aiSelectDocument(documentId, title, { scroll = false } = {}) {
  state.aiDocumentId = documentId || null;
  state.aiDocumentTitle = documentId ? title || "" : "";
  state.aiMessages = [];
  state.aiSuggestions = [];
  state.aiBusy = false;
  els.aiSend.disabled = false;
  setAiStatus("");
  if (documentId) {
    els.aiDocumentHint.textContent = "Документ выбран";
    state.aiMessages.push({
      role: "system",
      content: `Документ: «${state.aiDocumentTitle}». Отвечаю только по его тексту и реквизитам.`,
    });
    state.aiSuggestions = [
      "О чём этот документ?",
      "Какие сроки вступления в силу?",
      "Кого касается документ?",
    ];
  } else {
    els.aiDocumentHint.textContent = "Документ не выбран";
  }
  renderAiDocumentOptions();
  renderAiMessages();
  renderAiSuggestions();
  if (scroll) {
    els.aiPanel.scrollIntoView({ behavior: "smooth", block: "start" });
    els.aiInput.focus({ preventScroll: true });
  }
}

async function askAi(question) {
  const text = String(question || "").trim();
  if (!text) return;
  if (!state.aiDocumentId) {
    setAiStatus("Сначала выберите документ из списка или карточки.", true);
    return;
  }
  if (state.aiBusy) return;

  const history = state.aiMessages
    .filter(
      (message) =>
        (message.role === "user" || message.role === "assistant") &&
        !message.pending
    )
    .slice(-10)
    .map((message) => ({
      role: message.role,
      content: message.content.slice(0, 4000),
    }));

  state.aiBusy = true;
  els.aiSend.disabled = true;
  els.aiInput.value = "";
  setAiStatus("ИИ-агент готовит ответ…");
  state.aiMessages.push({ role: "user", content: text });
  state.aiMessages.push({ role: "assistant", content: "", pending: true });
  state.aiSuggestions = [];
  renderAiMessages();
  renderAiSuggestions();

  try {
    const answer = await api(
      `/api/v1/documents/${state.aiDocumentId}/ask`,
      {
        method: "POST",
        body: JSON.stringify({ question: text, history }),
      }
    );
    const target = state.aiMessages[state.aiMessages.length - 1];
    target.pending = false;
    target.content = answer.answer;
    target.method = answer.method;
    target.quotes = answer.quotes || [];
    state.aiSuggestions = answer.suggested_questions || [];
    setAiStatus(
      answer.method === "llm"
        ? "Ответ сгенерирован LLM по тексту документа."
        : "LLM недоступна: ответ собран из фрагментов документа."
    );
  } catch (error) {
    const target = state.aiMessages[state.aiMessages.length - 1];
    target.pending = false;
    target.error = true;
    target.content = `Не удалось получить ответ: ${error.message}`;
    setAiStatus(`Ошибка: ${error.message}`, true);
  } finally {
    state.aiBusy = false;
    els.aiSend.disabled = false;
    renderAiMessages();
    renderAiSuggestions();
  }
}

function resetAiDialog() {
  aiSelectDocument(state.aiDocumentId, state.aiDocumentTitle);
}

function wsUrl() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/api/v1/ws?token=${encodeURIComponent(state.token)}`;
}

function connectWs() {
  if (state.ws) {
    state.ws.close();
    state.ws = null;
  }
  setWsStatus("Live: подключение...", "offline");
  logWs("Подключаюсь к WebSocket...");
  const ws = new WebSocket(wsUrl());
  state.ws = ws;

  ws.onopen = () => {
    state.wsConnected = true;
    setWsStatus("Live: подключён", "online");
    els.wsConnect.textContent = "Отключиться";
    logWs("WebSocket подключён");
    sendWs({ action: "stats" });
  };

  ws.onmessage = (event) => {
    let payload;
    try {
      payload = JSON.parse(event.data);
    } catch {
      logWs(`Неизвестное сообщение: ${event.data}`);
      return;
    }
    handleWsEvent(payload);
  };

  ws.onerror = () => {
    setWsStatus("Live: ошибка", "error");
    setBusy(false);
    logWs("Ошибка WebSocket");
  };

  ws.onclose = (event) => {
    state.wsConnected = false;
    state.ws = null;
    setBusy(false);
    setWsStatus("Live: выключен", "offline");
    els.wsConnect.textContent = "Подключиться";
    if (event.code === 1008) {
      logWs("WebSocket отключён: неверный API-токен");
    } else {
      logWs(`WebSocket отключён (код ${event.code})`);
    }
  };
}

function sendWs(payload) {
  if (!state.ws || state.ws.readyState !== WebSocket.OPEN) {
    logWs("WebSocket не подключён");
    return false;
  }
  state.ws.send(JSON.stringify(payload));
  return true;
}

function handleWsEvent(payload) {
  switch (payload.type) {
    case "connected":
      logWs(`Сервер: ${payload.app}`);
      break;
    case "stats":
      logWs(
        `Статистика: всего ${payload.total}, ` +
          `critical ${payload.importance?.critical || 0}, ` +
          `important ${payload.importance?.important || 0}, ` +
          `informational ${payload.importance?.informational || 0}`
      );
      break;
    case "sync_started":
      setBusy(true);
      logWs("Синхронизация запущена");
      break;
    case "sync_finished":
      setBusy(false);
      logWs(`Синхронизация завершена: ${JSON.stringify(payload.stats)}`);
      load();
      break;
    case "analysis_started":
      setBusy(true);
      logWs(`Анализ запущен: ${payload.total} документов`);
      break;
    case "analysis_progress":
      logWs(
        `[${payload.processed}/${payload.total}] ${payload.external_id} · ` +
          `${payload.importance || "?"} ${payload.importance_score ?? "—"} · ` +
          `${payload.title || ""}`
      );
      break;
    case "analysis_error":
      logWs(`Ошибка ${payload.external_id}: ${payload.message}`);
      break;
    case "analysis_finished":
      setBusy(false);
      logWs(
        `Анализ завершён: обработано ${payload.analyzed}, ошибок ${payload.failed}`
      );
      load();
      break;
    case "documents_updated":
      load();
      break;
    case "busy":
      logWs(`Занято: ${payload.message}`);
      break;
    case "error":
      logWs(`Ошибка: ${payload.message}`);
      break;
    case "pong":
      logWs("pong");
      break;
    default:
      logWs(`Событие: ${JSON.stringify(payload)}`);
  }
}

async function api(path, options = {}) {
  const headers = {
    "X-API-Token": state.token,
    ...(options.headers || {}),
  };
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers["Content-Type"]
  ) {
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (Array.isArray(data.detail)) {
        message = data.detail
          .map((item) => `${(item.loc || []).join(".")}: ${item.msg}`)
          .join("; ");
      } else {
        message = data.message || data.detail || message;
      }
    } catch {
      // ignore non-json errors
    }
    if (response.status === 401 || response.status === 403) {
      message = "Неверный API-токен";
    }
    throw new Error(message);
  }
  return response.json();
}

function buildQuery() {
  const params = new URLSearchParams({
    limit: String(state.pageSize),
    offset: String((state.page - 1) * state.pageSize),
  });
  const filters = [
    ["q", els.search.value.trim()],
    ["importance", els.importance.value],
    ["importance_type", els.type.value],
    ["source", els.source.value],
    ["analysis_status", els.analysisStatus.value],
    ["date_from", els.dateFrom.value],
    ["date_to", els.dateTo.value],
  ];
  for (const [key, value] of filters) {
    if (value) params.set(key, value);
  }
  return params;
}

async function load() {
  setBusy(true);
  setStatus("Загружаю документы...");
  try {
    const params = buildQuery();
    const [health, documents, stats] = await Promise.all([
      api("/health"),
      api(`/api/v1/documents?${params.toString()}`),
      api("/api/v1/documents/stats"),
    ]);
    state.documents = documents.items || [];
    state.total = documents.total || 0;
    state.stats = stats;
    const pages = Math.max(1, Math.ceil(state.total / state.pageSize));
    if (state.page > pages) {
      state.page = pages;
      await load();
      return;
    }
    setStatus(
      `API: ${health.status} · найдено документов: ${state.total} · страница ${state.page} из ${pages}`
    );
    renderStats();
    renderList();
    renderPagination();
    renderAiDocumentOptions();
  } catch (error) {
    setStatus(`Ошибка: ${error.message}`, true);
    els.list.innerHTML = '<div class="empty">Не удалось загрузить документы</div>';
  } finally {
    setBusy(false);
  }
}

function renderStats() {
  const stats = state.stats || {};
  const cards = [
    ["Всего документов", stats.total ?? 0],
    ["Критических", stats.critical ?? 0],
    ["Важных", stats.important ?? 0],
    ["Информационных", stats.informational ?? 0],
    ["С полным текстом", stats.with_text ?? 0],
    ["Анализ завершён", stats.analyzed ?? 0],
  ];
  els.stats.innerHTML = cards
    .map(
      ([label, value]) => `
        <div class="stat">
          <div class="value">${value}</div>
          <div class="label">${escapeHtml(label)}</div>
        </div>`
    )
    .join("");
}

function renderPagination() {
  const pages = Math.max(1, Math.ceil(state.total / state.pageSize));
  els.pagination.hidden = state.total === 0;
  els.pageInfo.textContent = `Страница ${state.page} из ${pages} · документов: ${state.total}`;
  els.prevPage.disabled = state.page <= 1;
  els.nextPage.disabled = state.page >= pages;
}

function renderDetailed(text) {
  const lines = escapeHtml(text || "Подробная сводка ещё не готова").split("\n");
  let html = "";
  let inList = false;
  const closeList = () => {
    if (inList) {
      html += "</ul>";
      inList = false;
    }
  };
  for (const rawLine of lines) {
    const line = rawLine.trimEnd();
    if (line.startsWith("## ")) {
      closeList();
      html += `<h3>${line.slice(3)}</h3>`;
    } else if (line.startsWith("- ")) {
      if (!inList) {
        html += "<ul>";
        inList = true;
      }
      html += `<li>${line.slice(2)}</li>`;
    } else if (line.trim()) {
      closeList();
      html += `<p>${line}</p>`;
    } else {
      closeList();
    }
  }
  closeList();
  return html;
}

function renderList() {
  const documents = state.documents;
  if (!documents.length) {
    els.list.innerHTML = '<div class="empty">Ничего не найдено</div>';
    return;
  }

  els.list.innerHTML = documents
    .map((doc) => {
      const importance = doc.importance || "pending";
      const importanceLabel = IMPORTANCE_LABELS[importance] || "Без оценки";
      const typeLabel = TYPE_LABELS[doc.importance_type] || "—";
      const score = doc.importance_score ?? "—";
      const status = doc.analysis_status || "pending";
      const meta = [
        doc.doc_type,
        doc.number ? `№ ${doc.number}` : null,
        formatDate(doc.publish_date),
        doc.authority,
      ]
        .filter(Boolean)
        .map(escapeHtml)
        .join(" · ");
      const links = [
        doc.url
          ? `<a href="${escapeHtml(doc.url)}" target="_blank" rel="noopener">Официальная страница</a>`
          : "",
        doc.file_url
          ? `<a href="${escapeHtml(doc.file_url)}" target="_blank" rel="noopener">PDF</a>`
          : "",
        `<button class="btn btn-small ask-document" type="button" data-document-id="${escapeHtml(doc.id)}" data-document-title="${escapeHtml(doc.title)}">Спросить ИИ</button>`,
        `<button class="btn btn-small edit-text" type="button" data-document-id="${escapeHtml(doc.id)}">Редактировать текст</button>`,
      ]
        .filter(Boolean)
        .join("");
      const short = doc.short_summary || doc.summary || "Сводка ещё не готова";
      const detailed = doc.detailed_summary || "Подробная сводка ещё не готова";

      return `
        <article class="card">
          <div class="badges">
            <span class="badge ${escapeHtml(importance)}">${escapeHtml(importanceLabel)} · ${escapeHtml(score)}</span>
            <span class="badge type">${escapeHtml(typeLabel)}</span>
            <span class="badge ${status === "done" ? "done" : "pending"}">${escapeHtml(status)}</span>
            ${doc.needs_ocr ? '<span class="badge pending">OCR не выполнен</span>' : ""}
          </div>
          <h2 class="title">${escapeHtml(doc.title)}</h2>
          <p class="meta">${meta || "Реквизиты не указаны"}</p>
          <p class="short">${escapeHtml(short)}</p>
          <details class="details score-reason">
            <summary>Почему такой score</summary>
            <p class="detailed">${escapeHtml(doc.importance_reason || "Объяснение не сохранено")}</p>
          </details>
          <details class="details">
            <summary>Подробная сводка</summary>
            <div class="detailed">${renderDetailed(detailed)}</div>
          </details>
          <div class="links">${links}</div>
        </article>`;
    })
    .join("");

  for (const button of els.list.querySelectorAll(".edit-text")) {
    button.addEventListener("click", () => openTextEditor(button.dataset.documentId));
  }
  for (const button of els.list.querySelectorAll(".ask-document")) {
    button.addEventListener("click", () =>
      aiSelectDocument(
        button.dataset.documentId,
        button.dataset.documentTitle,
        { scroll: true }
      )
    );
  }
}

async function openTextEditor(documentId) {
  if (!documentId) return;
  state.editing = documentId;
  els.editorStatus.textContent = "Загружаю полный текст...";
  els.editorTitle.textContent = "";
  els.editorText.value = "";
  els.editor.showModal();
  try {
    const document = await api(`/api/v1/documents/${documentId}`);
    els.editorTitle.textContent = document.title;
    els.editorText.value = document.text || "";
    els.editorStatus.textContent = document.needs_ocr
      ? "OCR не выполнялся: проверьте и при необходимости исправьте текст."
      : "После сохранения анализ будет сброшен в «ожидает анализа».";
  } catch (error) {
    els.editorStatus.textContent = `Ошибка: ${error.message}`;
  }
}

function closeTextEditor() {
  state.editing = null;
  els.editor.close();
}

async function saveText() {
  if (!state.editing) return;
  const text = els.editorText.value.trim();
  if (!text) {
    els.editorStatus.textContent = "Текст не может быть пустым.";
    return;
  }
  els.editorSave.disabled = true;
  els.editorStatus.textContent = "Сохраняю текст...";
  try {
    await api(`/api/v1/documents/${state.editing}/text`, {
      method: "PATCH",
      body: JSON.stringify({ text }),
    });
    closeTextEditor();
    await load();
    setStatus("Текст сохранён. Документ ожидает повторного анализа.");
  } catch (error) {
    els.editorStatus.textContent = `Ошибка: ${error.message}`;
  } finally {
    els.editorSave.disabled = false;
  }
}

async function runAction(path, label, wsPayload) {
  if (wsPayload && sendWs(wsPayload)) {
    setStatus(`${label} через WebSocket... Следи за Live-событиями.`);
    return;
  }

  setBusy(true);
  setStatus(`${label}... Это может занять несколько минут.`);
  try {
    const result = await api(path, { method: "POST" });
    setStatus(`${label}: ${JSON.stringify(result)}`);
    await load();
  } catch (error) {
    setStatus(`Ошибка: ${error.message}`, true);
  } finally {
    setBusy(false);
  }
}

els.token.value = state.token;
els.token.addEventListener("change", () => {
  state.token = els.token.value.trim();
  localStorage.setItem("docflow_token", state.token);
  load();
  connectWs();
});
let searchTimer = null;
els.refresh.addEventListener("click", load);
els.search.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    state.page = 1;
    load();
  }, 350);
});
for (const element of [
  els.importance,
  els.type,
  els.source,
  els.analysisStatus,
  els.dateFrom,
  els.dateTo,
]) {
  element.addEventListener("change", () => {
    state.page = 1;
    load();
  });
}
els.prevPage.addEventListener("click", () => {
  if (state.page > 1) {
    state.page -= 1;
    load();
  }
});
els.nextPage.addEventListener("click", () => {
  const pages = Math.max(1, Math.ceil(state.total / state.pageSize));
  if (state.page < pages) {
    state.page += 1;
    load();
  }
});
els.sync.addEventListener("click", () =>
  runAction("/api/v1/documents/sync", "Синхронизация", { action: "sync" })
);
els.analyze.addEventListener("click", () =>
  runAction("/api/v1/documents/analyze-pending?limit=100", "Анализ документов", {
    action: "analyze",
    limit: 100,
  })
);
els.reanalyze.addEventListener("click", () => {
  if (confirm("Пересчитать важность и сводки для всех документов через LLM?")) {
    runAction(
      "/api/v1/documents/analyze-pending?limit=500&force=true",
      "Пересчёт важности",
      null
    );
  }
});
els.editorSave.addEventListener("click", saveText);
els.editorCancel.addEventListener("click", closeTextEditor);
els.editorClose.addEventListener("click", closeTextEditor);
els.wsConnect.addEventListener("click", () => {
  if (state.wsConnected) {
    state.ws?.close();
  } else {
    connectWs();
  }
});
els.wsClear.addEventListener("click", () => {
  els.wsLog.textContent = "";
});
els.aiDocument.addEventListener("change", () => {
  const option = els.aiDocument.selectedOptions[0];
  const documentId = els.aiDocument.value || null;
  const title = documentId
    ? option?.dataset.title || option?.textContent || ""
    : "";
  aiSelectDocument(documentId, title);
});
els.aiForm.addEventListener("submit", (event) => {
  event.preventDefault();
  askAi(els.aiInput.value);
});
els.aiInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    askAi(els.aiInput.value);
  }
});
els.aiReset.addEventListener("click", resetAiDialog);

load();
connectWs();
