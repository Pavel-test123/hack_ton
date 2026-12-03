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
};

const els = {
  token: document.getElementById("token"),
  refresh: document.getElementById("refresh"),
  sync: document.getElementById("sync"),
  analyze: document.getElementById("analyze"),
  search: document.getElementById("search"),
  importance: document.getElementById("importance"),
  type: document.getElementById("type"),
  stats: document.getElementById("stats"),
  status: document.getElementById("status"),
  list: document.getElementById("list"),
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
  for (const button of [els.refresh, els.sync, els.analyze]) {
    button.disabled = busy;
  }
}

async function api(path, options = {}) {
  const headers = {
    "X-API-Token": state.token,
    ...(options.headers || {}),
  };
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      message = data.message || data.detail || message;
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

async function load() {
  setBusy(true);
  setStatus("Загружаю документы...");
  try {
    const [health, documents] = await Promise.all([
      api("/health"),
      api("/api/v1/documents?limit=200"),
    ]);
    state.documents = documents.items || [];
    setStatus(`API: ${health.status} · документов: ${documents.total}`);
    renderStats();
    renderList();
  } catch (error) {
    setStatus(`Ошибка: ${error.message}`, true);
    els.list.innerHTML = '<div class="empty">Не удалось загрузить документы</div>';
  } finally {
    setBusy(false);
  }
}

function renderStats() {
  const docs = state.documents;
  const count = (value) => docs.filter((doc) => doc.importance === value).length;
  const withText = docs.filter((doc) => !doc.needs_ocr).length;
  const done = docs.filter((doc) => doc.analysis_status === "done").length;
  const stats = [
    ["Всего документов", docs.length],
    ["Критических", count("critical")],
    ["Важных", count("important")],
    ["Информационных", count("informational")],
    ["С полным текстом", withText],
    ["Анализ завершён", done],
  ];
  els.stats.innerHTML = stats
    .map(
      ([label, value]) => `
        <div class="stat">
          <div class="value">${value}</div>
          <div class="label">${escapeHtml(label)}</div>
        </div>`
    )
    .join("");
}

function normalized(value) {
  return String(value ?? "").toLowerCase();
}

function filteredDocuments() {
  const query = normalized(els.search.value.trim());
  const importance = els.importance.value;
  const type = els.type.value;
  return state.documents
    .filter((doc) => {
      if (importance && doc.importance !== importance) return false;
      if (type && doc.importance_type !== type) return false;
      if (!query) return true;
      const haystack = [
        doc.title,
        doc.number,
        doc.authority,
        doc.doc_type,
        doc.short_summary,
        doc.detailed_summary,
      ]
        .map(normalized)
        .join(" ");
      return haystack.includes(query);
    })
    .sort((a, b) => {
      const score = (b.importance_score ?? 0) - (a.importance_score ?? 0);
      if (score !== 0) return score;
      return String(b.publish_date || "").localeCompare(String(a.publish_date || ""));
    });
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
  const documents = filteredDocuments();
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
}

async function runAction(path, label) {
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
});
els.refresh.addEventListener("click", load);
els.search.addEventListener("input", renderList);
els.importance.addEventListener("change", renderList);
els.type.addEventListener("change", renderList);
els.sync.addEventListener("click", () =>
  runAction("/api/v1/documents/sync", "Синхронизация")
);
els.analyze.addEventListener("click", () =>
  runAction("/api/v1/documents/analyze-pending?limit=100", "Анализ документов")
);

load();
