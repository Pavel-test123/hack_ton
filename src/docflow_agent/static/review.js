const state = {
  token: localStorage.getItem("docflow_token") || "dev-token",
  report: null,
  filter: "",
  historyItems: [],
  historyTotal: 0,
  historyLimit: 10,
  historyRetentionDays: 0,
  historyApproval: "",
  activeReviewId: null,
  approval: null,
};

const els = {
  token: document.getElementById("token"),
  form: document.getElementById("upload-form"),
  file: document.getElementById("file"),
  submit: document.getElementById("submit"),
  download: document.getElementById("download"),
  status: document.getElementById("status"),
  progressWrap: document.getElementById("progress-wrap"),
  progressBar: document.getElementById("progress-bar"),
  progressLabel: document.getElementById("progress-label"),
  history: document.getElementById("history"),
  historyCount: document.getElementById("history-count"),
  historyFilters: document.getElementById("history-filters"),
  historyRefresh: document.getElementById("history-refresh"),
  historyMore: document.getElementById("history-more"),
  summary: document.getElementById("summary"),
  documentSummaryPanel: document.getElementById("document-summary-panel"),
  documentSummaryMethod: document.getElementById("document-summary-method"),
  documentSummaryShort: document.getElementById("document-summary-short"),
  documentSummarySections: document.getElementById("document-summary-sections"),
  approvalPanel: document.getElementById("approval-panel"),
  approvalBadge: document.getElementById("approval-badge"),
  approvalMeta: document.getElementById("approval-meta"),
  approvalComment: document.getElementById("approval-comment"),
  approveBtn: document.getElementById("approve-btn"),
  rejectBtn: document.getElementById("reject-btn"),
  referencesPanel: document.getElementById("references-panel"),
  references: document.getElementById("references"),
  findingsPanel: document.getElementById("findings-panel"),
  findings: document.getElementById("findings"),
  filters: document.getElementById("filters"),
  recommendationsPanel: document.getElementById("recommendations-panel"),
  recommendations: document.getElementById("recommendations"),
  coveragePanel: document.getElementById("coverage-panel"),
  coverage: document.getElementById("coverage"),
};

const SEVERITY_LABELS = {
  critical: "Критично",
  major: "Важно",
  minor: "Некритично",
  info: "Инфо",
};

const STATUS_LABELS = {
  blocked: "Заблокировано",
  needs_work: "Требует доработки",
  ready_for_review: "Готово к проверке",
};

const APPROVAL_LABELS = {
  pending: "На проверке",
  approved: "Подтверждено",
  rejected: "Отклонено",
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
  els.status.textContent = message;
  els.status.classList.toggle("error", isError);
}

function setBusy(busy) {
  els.submit.disabled = busy;
  els.submit.textContent = busy ? "Проверяю..." : "Проверить";
}

function setProgress(percent, message) {
  const value = Math.max(0, Math.min(100, Number(percent) || 0));
  els.progressWrap.hidden = false;
  els.progressBar.style.width = `${value}%`;
  els.progressLabel.textContent = `${value}% · ${message || ""}`;
}

function formatDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function statusBadgeClass(status) {
  if (status === "blocked") return "critical";
  if (status === "needs_work") return "major";
  return "info";
}

async function readErrorMessage(response) {
  try {
    const data = await response.json();
    return data.message || data.detail || `HTTP ${response.status}`;
  } catch {
    return `HTTP ${response.status}`;
  }
}

function approvalBadgeClass(status) {
  if (status === "approved") return "approved";
  if (status === "rejected") return "rejected";
  return "pending";
}

function findHistoryItem(reviewId) {
  return state.historyItems.find((item) => item.review_id === reviewId) || null;
}

function renderHistoryFilters() {
  const items = [
    ["", "Все"],
    ["pending", "На проверке"],
    ["approved", "Подтверждённые"],
    ["rejected", "Отклонённые"],
  ];
  els.historyFilters.innerHTML = items
    .map(
      ([value, label]) => `
        <button class="filter ${state.historyApproval === value ? "active" : ""}"
                data-approval="${value}" type="button">${escapeHtml(label)}</button>`,
    )
    .join("");
  for (const button of els.historyFilters.querySelectorAll(".filter")) {
    button.addEventListener("click", () => {
      state.historyApproval = button.dataset.approval || "";
      refreshHistory(true);
    });
  }
}

function renderHistory() {
  renderHistoryFilters();
  if (!state.historyItems.length) {
    const suffix = state.historyRetentionDays
      ? ` · хранится ${state.historyRetentionDays} дней`
      : "";
    els.historyCount.textContent = `Сохранённых проверок пока нет${suffix}`;
    els.history.innerHTML =
      '<div class="empty">Проверь первый PDF — отчёт появится здесь</div>';
    els.historyMore.hidden = true;
    return;
  }

  const retention = state.historyRetentionDays
    ? ` · хранится ${state.historyRetentionDays} дней`
    : "";
  els.historyCount.textContent = `Всего проверок: ${state.historyTotal}${retention}`;
  els.history.innerHTML = state.historyItems
    .map((item) => {
      const name = item.source_file || item.title || "Без названия";
      const status = item.status || "";
      const statusLabel = STATUS_LABELS[status] || status;
      const approval = item.approval_status || "pending";
      const counts = item.counts || {};
      return `
        <button class="history-item ${item.review_id === state.activeReviewId ? "active" : ""}"
                type="button" data-review-id="${escapeHtml(item.review_id)}">
          <span class="history-head">
            <span class="history-file">${escapeHtml(name)}</span>
            <span class="badge ${statusBadgeClass(status)}">${escapeHtml(statusLabel)}</span>
            <span class="badge ${approvalBadgeClass(approval)}">${escapeHtml(APPROVAL_LABELS[approval] || approval)}</span>
          </span>
          <span class="history-meta">
            ${escapeHtml(formatDate(item.created_at))} · ${item.score ?? 0}/100 ·
            критично ${counts.critical ?? 0} · всего ${counts.total ?? 0}
            ${item.created_by ? ` · автор: ${escapeHtml(item.created_by)}` : ""}
          </span>
        </button>`;
    })
    .join("");

  for (const button of els.history.querySelectorAll(".history-item")) {
    button.addEventListener("click", () => {
      loadHistoryItem(button.dataset.reviewId);
    });
  }
  els.historyMore.hidden = state.historyItems.length >= state.historyTotal;
}

function renderApproval() {
  if (!state.report || !state.approval) {
    els.approvalPanel.hidden = true;
    return;
  }
  const approval = state.approval;
  const status = approval.approval_status || "pending";
  els.approvalPanel.hidden = false;
  els.approvalBadge.textContent = APPROVAL_LABELS[status] || status;
  els.approvalBadge.className = `badge ${approvalBadgeClass(status)}`;
  const meta = [];
  if (approval.created_by) meta.push(`Автор: ${approval.created_by}`);
  if (approval.approved_by) meta.push(`Решение: ${approval.approved_by}`);
  if (approval.approved_at) meta.push(formatDate(approval.approved_at));
  els.approvalMeta.textContent = meta.join(" · ") || "Решение ещё не принято";
  els.approvalComment.value = approval.approval_comment || "";
}

async function setApproval(status) {
  if (!state.report) return;
  els.approveBtn.disabled = true;
  els.rejectBtn.disabled = true;
  try {
    const response = await fetch(
      `/api/v1/checks/${state.report.review_id}/approval`,
      {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          "X-API-Token": state.token,
        },
        body: JSON.stringify({
          status,
          comment: els.approvalComment.value.trim() || null,
        }),
      },
    );
    if (!response.ok) {
      throw new Error(await readErrorMessage(response));
    }
    const updated = await response.json();
    state.approval = updated;
    state.historyItems = state.historyItems.map((item) =>
      item.review_id === updated.review_id ? updated : item,
    );
    renderHistory();
    renderApproval();
    await refreshHistory(true);
    state.approval = updated;
    renderApproval();
    setStatus(`Решение сохранено: ${APPROVAL_LABELS[status] || status}`);
  } catch (error) {
    setStatus(`Ошибка сохранения решения: ${error.message}`, true);
  } finally {
    els.approveBtn.disabled = false;
    els.rejectBtn.disabled = false;
  }
}

async function refreshHistory(reset = true) {
  if (reset) {
    state.historyItems = [];
    state.historyTotal = 0;
  }
  const offset = reset ? 0 : state.historyItems.length;
  const params = new URLSearchParams({
    limit: String(state.historyLimit),
    offset: String(offset),
  });
  if (state.historyApproval) params.set("approval", state.historyApproval);
  els.historyRefresh.disabled = true;
  try {
    const response = await fetch(`/api/v1/checks?${params.toString()}`, {
      headers: { "X-API-Token": state.token },
    });
    if (!response.ok) {
      throw new Error(await readErrorMessage(response));
    }
    const data = await response.json();
    state.historyItems = reset
      ? data.items || []
      : [...state.historyItems, ...(data.items || [])];
    state.historyTotal = data.total || 0;
    state.historyRetentionDays = data.retention_days || 0;
    if (state.activeReviewId) {
      state.approval = findHistoryItem(state.activeReviewId);
      renderApproval();
    }
    renderHistory();
  } catch (error) {
    els.historyCount.textContent = `История недоступна: ${error.message}`;
    if (!state.historyItems.length) {
      els.history.innerHTML =
        '<div class="empty">Не удалось загрузить историю проверок</div>';
    }
  } finally {
    els.historyRefresh.disabled = false;
  }
}

async function loadHistoryItem(reviewId) {
  if (!reviewId) return;
  setStatus("Загружаю сохранённый отчёт...");
  try {
    const response = await fetch(`/api/v1/checks/${reviewId}`, {
      headers: { "X-API-Token": state.token },
    });
    if (!response.ok) {
      throw new Error(await readErrorMessage(response));
    }
    state.report = await response.json();
    state.activeReviewId = reviewId;
    state.approval = findHistoryItem(reviewId);
    state.filter = "";
    els.progressWrap.hidden = true;
    renderReport();
    renderApproval();
    renderHistory();
    setStatus(`Отчёт от ${formatDate(state.report.created_at)} загружен`);
    els.summary.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    setStatus(`Ошибка загрузки отчёта: ${error.message}`, true);
  }
}

async function upload() {
  const file = els.file.files?.[0];
  if (!file) {
    setStatus("Выберите PDF-файл", true);
    return;
  }
  setBusy(true);
  state.report = null;
  setProgress(0, "Подключаюсь...");
  setStatus("Проверяю PDF в реальном времени...");
  try {
    await uploadViaWebSocket(file);
  } catch (error) {
    setStatus(`WebSocket недоступен, пробую обычный запрос: ${error.message}`);
    try {
      await uploadViaHttp(file);
    } catch (httpError) {
      setStatus(`Ошибка: ${httpError.message}`, true);
    }
  } finally {
    setBusy(false);
    if (state.report) {
      state.activeReviewId = state.report.review_id;
      await refreshHistory(true);
      state.approval = findHistoryItem(state.activeReviewId);
      renderApproval();
    }
  }
}

function uploadViaWebSocket(file) {
  return new Promise((resolve, reject) => {
    const protocol = location.protocol === "https:" ? "wss" : "ws";
    const url = `${protocol}://${location.host}/api/v1/checks/ws?token=${encodeURIComponent(state.token)}&filename=${encodeURIComponent(file.name)}`;
    const socket = new WebSocket(url);
    socket.binaryType = "arraybuffer";
    let finished = false;

    socket.onopen = async () => {
      try {
        socket.send(await file.arrayBuffer());
      } catch (error) {
        finished = true;
        reject(error);
        socket.close();
      }
    };

    socket.onmessage = (event) => {
      let data;
      try {
        data = JSON.parse(event.data);
      } catch {
        return;
      }
      if (data.stage === "error") {
        finished = true;
        reject(new Error(data.error || data.message || "Ошибка проверки"));
        socket.close();
        return;
      }
      if (data.report) {
        finished = true;
        state.report = data.report;
        setProgress(100, "Готово");
        setStatus(`Проверка завершена: ${state.report.counts.total} находок`);
        renderReport();
        resolve();
        socket.close();
        return;
      }
      setProgress(data.percent || 0, data.message || data.stage || "Проверка");
    };

    socket.onerror = () => {
      if (finished) return;
      finished = true;
      reject(new Error("WebSocket error"));
    };

    socket.onclose = () => {
      if (finished) return;
      finished = true;
      reject(new Error("WebSocket closed before report"));
    };
  });
}

async function uploadViaHttp(file) {
  const formData = new FormData();
  formData.append("file", file);
  setProgress(0, "Загрузка через HTTP...");
  const response = await fetch("/api/v1/checks", {
    method: "POST",
    headers: { "X-API-Token": state.token },
    body: formData,
  });
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      message = data.message || data.detail || message;
    } catch {
      // ignore non-json
    }
    throw new Error(message);
  }
  state.report = await response.json();
  setProgress(100, "Готово");
  setStatus(`Проверка завершена: ${state.report.counts.total} находок`);
  renderReport();
}

function renderReport() {
  if (!state.report) return;
  state.activeReviewId = state.report.review_id;
  state.filter = "";
  renderSummary();
  renderDocumentSummary();
  renderReferences();
  renderFindings();
  renderRecommendations();
  ensureFixBlock();
  resetFixBlock();
  renderCoverage();
  els.download.hidden = false;
}

function renderSummary() {
  const report = state.report;
  const status = report.status;
  const statusClass =
    status === "blocked" ? "critical" : status === "needs_work" ? "major" : "ok";
  const quality = report.document?.parse_quality || {};
  const cards = [
    [
      "Статус",
      STATUS_LABELS[status] || status,
      statusClass,
      `${report.counts.critical} critical · ${report.counts.major} major`,
    ],
    [
      "Оценка",
      `${report.scores.overall}/100`,
      "",
      `структура ${report.scores.structure ?? "—"} · язык ${report.scores.language ?? "—"}`,
    ],
    [
      "Тип акта",
      report.document?.document_type || "не определён",
      "",
      `confidence ${Math.round((report.document?.type_confidence || 0) * 100)}%`,
    ],
    [
      "Парсинг",
      quality.status || "—",
      quality.status === "ok" ? "ok" : "major",
      quality.ocr_used ? "использован OCR" : "текстовый слой",
    ],
  ];
  els.summary.hidden = false;
  els.summary.innerHTML = cards
    .map(
      ([label, value, cls, hint]) => `
        <div class="summary-card ${cls}">
          <div class="label">${escapeHtml(label)}</div>
          <div class="value">${escapeHtml(value)}</div>
          <div class="hint">${escapeHtml(hint)}</div>
        </div>`,
    )
    .join("");
}

function renderDocumentSummary() {
  const summary = state.report.document_summary || {};
  const sections = summary.sections || [];
  const hasContent = summary.short_summary || summary.detailed_summary;
  if (!hasContent && !sections.length) {
    els.documentSummaryPanel.hidden = true;
    return;
  }
  els.documentSummaryPanel.hidden = false;
  els.documentSummaryMethod.textContent =
    summary.method === "llm" ? "LLM" : "правила";
  els.documentSummaryShort.textContent = summary.short_summary || "";
  els.documentSummaryShort.hidden = !summary.short_summary;
  if (sections.length) {
    els.documentSummarySections.innerHTML = sections
      .map(
        (section) => `
          <article class="document-summary-section">
            <h3>${escapeHtml(section.title)}</h3>
            <p>${escapeHtml(section.text || "").replace(/\n/g, "<br>")}</p>
          </article>`,
      )
      .join("");
    return;
  }
  els.documentSummarySections.innerHTML = `
    <article class="document-summary-section">
      <p>${escapeHtml(summary.detailed_summary || "").replace(/\n/g, "<br>")}</p>
    </article>`;
}

function renderReferences() {
  const items = state.report.references || [];
  const related = state.report.local_documents || [];
  els.referencesPanel.hidden = false;
  if (!items.length && !related.length) {
    els.references.innerHTML =
      '<div class="empty">Ссылок на внешние акты не найдено</div>';
    return;
  }
  const statusLabels = {
    found: "найдено",
    not_found: "не найдено",
  };
  const legalStatusLabels = {
    active: "действует",
    repealed: "отменён",
    unknown: "статус не подтверждён",
  };
  const sourceTypeLabels = {
    official: "официальный источник",
    commercial: "коммерческая база",
    llm_inference: "предположение LLM",
    none: "источник не указан",
  };
  const referencesHtml = items
    .map((item) => {
      const status = item.found_in_registry ? "found" : "not_found";
      const cls = status === "found" ? "info" : "major";
      const localMatches = item.local_matches || [];
      const linkLabel =
        item.official_url_kind === "publication"
          ? "Карточка на publication.pravo.gov.ru"
          : "Официальный поиск";
      const legalStatus = item.status
        ? `<span class="badge ${item.status === "repealed" ? "critical" : item.status === "active" ? "info" : "major"}">${escapeHtml(legalStatusLabels[item.status] || item.status)}</span>`
        : "";
      const actual =
        item.actual === true
          ? '<span class="badge info">актуально</span>'
          : item.actual === false
            ? '<span class="badge critical">не актуально</span>'
            : "";
      const sourceType = item.source_type
        ? `<span class="badge">${escapeHtml(sourceTypeLabels[item.source_type] || item.source_type)}</span>`
        : "";
      const confidence =
        item.confidence !== null && item.confidence !== undefined
          ? `<span class="badge">уверенность ${Math.round(item.confidence * 100)}%</span>`
          : "";
      return `
        <article class="reference">
          <div class="reference-head">
            <span class="badge ${cls}">${escapeHtml(statusLabels[status])}</span>
            <strong>${escapeHtml(item.act_type)}${item.date_text ? ` от ${escapeHtml(item.date_text)}` : ""}${item.number ? ` № ${escapeHtml(item.number)}` : ""}</strong>
            ${legalStatus}
            ${actual}
            ${item.edition ? `<span class="badge">${escapeHtml(item.edition)}</span>` : ""}
            ${sourceType}
            ${confidence}
            ${localMatches.length ? '<span class="badge info">в локальной базе</span>' : ""}
          </div>
          ${item.title ? `<p>${escapeHtml(item.title)}</p>` : ""}
          ${item.issuer ? `<p class="muted">${escapeHtml(item.issuer)}</p>` : ""}
          ${item.source ? `<p class="muted">Источник: ${escapeHtml(item.source)}</p>` : ""}
          ${item.notes ? `<p class="muted">${escapeHtml(item.notes)}</p>` : ""}
          ${localMatches.length ? `<div class="local-matches"><div class="muted">Совпадения в локальной базе:</div>${localMatches.map(localDocumentHtml).join("")}</div>` : ""}
          <p>
            <a href="${escapeHtml(safeUrl(item.official_url))}" target="_blank" rel="noopener">
              ${escapeHtml(linkLabel)}
            </a>
            ${item.path ? `<span class="muted"> · ${escapeHtml(item.path)}</span>` : ""}
          </p>
          <div class="evidence">
            <blockquote>${escapeHtml(item.quote)}</blockquote>
          </div>
        </article>`;
    })
    .join("");
  const relatedHtml = related.length
    ? `<div class="related-local">
        <h3>Похожие документы в локальной базе</h3>
        ${related.map(localDocumentHtml).join("")}
      </div>`
    : "";
  els.references.innerHTML =
    (referencesHtml ||
      '<div class="empty">Ссылок на внешние акты не найдено</div>') +
    relatedHtml;
}

function localDocumentHtml(match) {
  const meta = [
    match.doc_type,
    match.number ? `№ ${match.number}` : "",
    match.document_date ? `от ${match.document_date}` : "",
    match.publish_date ? `опубл. ${match.publish_date}` : "",
  ]
    .filter(Boolean)
    .map(escapeHtml)
    .join(" · ");
  const link = match.url
    ? `<a href="${escapeHtml(safeUrl(match.url))}" target="_blank" rel="noopener">источник</a>`
    : "";
  return `<div class="local-match">
    <div class="local-match-title">${escapeHtml(match.title)}</div>
    ${meta ? `<div class="muted">${meta}</div>` : ""}
    ${link}
  </div>`;
}

function safeUrl(value) {
  return /^https?:\/\//i.test(String(value || "")) ? value : "#";
}

function renderFilters() {
  const counts = state.report.counts;
  const items = [
    ["", `Все ${counts.total}`],
    ["critical", `Критично ${counts.critical}`],
    ["major", `Важно ${counts.major}`],
    ["minor", `Некритично ${counts.minor}`],
    ["info", `Инфо ${counts.info}`],
  ];
  els.filters.innerHTML = items
    .map(
      ([value, label]) => `
        <button class="filter ${state.filter === value ? "active" : ""}"
                data-severity="${value}" type="button">${escapeHtml(label)}</button>`,
    )
    .join("");
  for (const button of els.filters.querySelectorAll(".filter")) {
    button.addEventListener("click", () => {
      state.filter = button.dataset.severity || "";
      renderFindings();
    });
  }
}

function renderFindings() {
  const report = state.report;
  const findings = (report.findings || []).filter(
    (item) => !state.filter || item.severity === state.filter,
  );
  els.findingsPanel.hidden = false;
  renderFilters();
  if (!findings.length) {
    els.findings.innerHTML = '<div class="empty">Находок нет</div>';
    return;
  }
  els.findings.innerHTML = findings
    .map((finding) => {
      const evidence = (finding.evidence || [])
        .map((item) => {
          const source = item.act_number
            ? `${item.act_title || "внешний акт"}, № ${item.act_number}, ${item.act_article || ""}`
            : `${item.path || "фрагмент"} · стр. ${item.page_from}`;
          return `
            <div class="evidence">
              <div class="source">${escapeHtml(source)}</div>
              <blockquote>${escapeHtml(item.quote)}</blockquote>
            </div>`;
        })
        .join("");
      return `
        <article class="finding ${escapeHtml(finding.severity)}">
          <div class="finding-head">
            <span class="badge ${escapeHtml(finding.severity)}">${escapeHtml(SEVERITY_LABELS[finding.severity] || finding.severity)}</span>
            <h3>${escapeHtml(finding.title)}</h3>
            <span class="badge">${escapeHtml(finding.type)}</span>
            ${finding.requirement_id ? `<span class="badge">${escapeHtml(finding.requirement_id)}</span>` : ""}
            <span class="badge">уверенность ${Math.round((finding.confidence || 0) * 100)}%</span>
          </div>
          ${finding.explanation ? `<p>${escapeHtml(finding.explanation)}</p>` : ""}
          ${finding.recommendation ? `<p class="recommendation">${escapeHtml(finding.recommendation)}</p>` : ""}
          ${evidence}
        </article>`;
    })
    .join("");
}

function renderRecommendations() {
  const items = state.report.recommendations || [];
  els.recommendationsPanel.hidden = false;
  if (!items.length) {
    els.recommendations.innerHTML = '<li class="muted">Рекомендаций нет</li>';
    return;
  }
  els.recommendations.innerHTML = items
    .map((item) => {
      const targets = (item.targets || (item.target ? [item.target] : [])).filter(Boolean);
      const merged =
        (item.finding_ids || []).length > 1
          ? `<span class="muted"> · объединено находок: ${item.finding_ids.length}</span>`
          : "";
      return `
        <li>
          <span class="priority">${escapeHtml(item.priority)}${item.requires_legal_review ? " · нужна проверка юриста" : ""}</span><br>
          ${escapeHtml(item.action)}
          ${targets.map((target) => `<span class="muted"> · ${escapeHtml(target)}</span>`).join("")}
          ${merged}
          ${item.rationale ? `<p class="recommendation-rationale muted">${escapeHtml(item.rationale)}</p>` : ""}
        </li>`;
    })
    .join("");
}

function ensureFixBlock() {
  let block = document.getElementById("fix-block");
  if (block) return block;
  block = document.createElement("div");
  block.id = "fix-block";
  block.className = "fix-block";
  block.innerHTML = `
    <textarea id="fix-instruction" rows="2"
      placeholder="Что исправить? Например: сделай формулировки короче и официальнее"></textarea>
    <div class="fix-actions">
      <button id="fix-btn" class="btn btn-accent" type="button">Исправить с ИИ</button>
      <button id="fix-download" class="btn" type="button" disabled>Скачать исправленную версию (.docx)</button>
      <span id="fix-status" class="muted"></span>
    </div>
    <div id="fix-plan" class="fix-plan"></div>`;
  els.recommendationsPanel.insertBefore(block, els.recommendations);
  document.getElementById("fix-btn").addEventListener("click", requestFix);
  document.getElementById("fix-download").addEventListener("click", downloadFixed);
  return block;
}

function resetFixBlock() {
  state.fixItems = [];
  const plan = document.getElementById("fix-plan");
  const status = document.getElementById("fix-status");
  const button = document.getElementById("fix-download");
  if (plan) plan.innerHTML = "";
  if (status) status.textContent = "";
  if (button) button.disabled = true;
}

async function requestFix() {
  if (!state.report) return;
  const button = document.getElementById("fix-btn");
  const download = document.getElementById("fix-download");
  const status = document.getElementById("fix-status");
  const plan = document.getElementById("fix-plan");
  const instruction = document.getElementById("fix-instruction")?.value.trim();
  button.disabled = true;
  download.disabled = true;
  status.textContent = "Готовлю правки...";
  plan.innerHTML = "";
  try {
    const response = await fetch(
      `/api/v1/checks/${state.report.review_id}/fix`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-API-Token": state.token,
        },
        body: JSON.stringify({ instruction: instruction || null }),
      },
    );
    if (!response.ok) {
      throw new Error(await readErrorMessage(response));
    }
    const data = await response.json();
    state.fixItems = data.items || [];
    const ready = state.fixItems.filter((item) => item.suggested && item.original);
    const canDownload = state.fixItems.some((item) => item.original);
    status.textContent = data.summary || "";
    if (canDownload && !ready.length) {
      status.textContent +=
        " Впишите свой вариант правки в поле под находкой и скачайте DOCX.";
    }
    download.disabled = !canDownload;
    plan.innerHTML = renderFixPlan(data);
  } catch (error) {
    status.textContent = `Ошибка: ${error.message}`;
  } finally {
    button.disabled = false;
  }
}

function renderFixPlan(plan) {
  const items = plan.items || [];
  if (!items.length) {
    return '<div class="empty">Правок не предложено</div>';
  }
  return items
    .map(
      (item) => `
        <article class="fix-item ${item.requires_legal_review ? "legal" : ""}">
          <div class="fix-head">
            <strong>${escapeHtml(item.title)}</strong>
            ${item.target ? `<span class="muted"> · ${escapeHtml(item.target)}</span>` : ""}
          </div>
          ${item.original ? `<div class="fix-before"><span>Было</span><blockquote>${escapeHtml(item.original)}</blockquote></div>` : ""}
          ${item.original ? `<div class="fix-after"><span>${item.suggested ? "Предлагается" : "Ваш вариант"}</span><textarea class="fix-suggested" data-fix-id="${escapeHtml(item.id)}" rows="3" placeholder="Введите исправленный текст для замены">${escapeHtml(item.suggested || "")}</textarea></div>` : '<div class="muted">Нет точной цитаты — правку нужно внести в файл вручную.</div>'}
          ${item.explanation ? `<p>${escapeHtml(item.explanation)}</p>` : ""}
          ${item.requires_legal_review ? '<span class="badge major">нужна проверка юриста</span>' : ""}
        </article>`,
    )
    .join("");
}

async function downloadFixed() {
  if (!state.report) return;
  const inputs = new Map(
    Array.from(document.querySelectorAll(".fix-suggested")).map((input) => [
      input.dataset.fixId,
      input.value.trim(),
    ]),
  );
  const items = (state.fixItems || [])
    .filter((item) => item.original)
    .map((item) => ({
      ...item,
      suggested: inputs.get(item.id) || item.suggested || "",
    }))
    .filter((item) => item.suggested);
  const status = document.getElementById("fix-status");
  if (!items.length) {
    status.textContent =
      "Впишите хотя бы один вариант правки в поле под находкой.";
    return;
  }
  const button = document.getElementById("fix-download");
  button.disabled = true;
  status.textContent = "Собираю исправленную версию...";
  try {
    const response = await fetch(
      `/api/v1/checks/${state.report.review_id}/fix/apply`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-API-Token": state.token,
        },
        body: JSON.stringify({ items }),
      },
    );
    if (!response.ok) {
      throw new Error(await readErrorMessage(response));
    }
    const blob = await response.blob();
    const name =
      filenameFromDisposition(response.headers.get("Content-Disposition")) ||
      `review-${state.report.review_id}-fixed.docx`;
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
    URL.revokeObjectURL(url);
    const applied = response.headers.get("X-Applied-Fixes");
    if (applied === "0") {
      status.textContent =
        "Файл скачан, но автоматически заменить фрагменты не удалось — проверьте журнал правок.";
    } else if (applied) {
      status.textContent = `Готово: применено правок ${applied}. Файл скачан.`;
    } else {
      status.textContent = "Готово. Файл скачан.";
    }
  } catch (error) {
    status.textContent = `Ошибка: ${error.message}`;
  } finally {
    button.disabled = false;
  }
}

function filenameFromDisposition(value) {
  if (!value) return "";
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(value);
  if (utf8) {
    try {
      return decodeURIComponent(utf8[1]);
    } catch {
      return "";
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(value);
  return plain ? plain[1] : "";
}

function renderCoverage() {
  const coverage = state.report.coverage || {};
  els.coveragePanel.hidden = false;
  const checks = (coverage.checks || [])
    .map((item) => `<span class="check">${escapeHtml(item)}</span>`)
    .join("");
  const limitations = (coverage.limitations || [])
    .map((item) => `<li>${escapeHtml(item)}</li>`)
    .join("");
  els.coverage.innerHTML = `
    <div class="checks">${checks}</div>
    <div class="muted">
      Корпус: ${escapeHtml(coverage.corpus_version || "—")} ·
      актов: ${coverage.corpus_acts ?? 0} ·
      внешняя сверка: ${coverage.external_checked ? "да" : "нет"}
    </div>
    ${limitations ? `<ul>${limitations}</ul>` : ""}
  `;
}

function downloadJson() {
  if (!state.report) return;
  const blob = new Blob([JSON.stringify(state.report, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `review-${state.report.review_id}.json`;
  link.click();
  URL.revokeObjectURL(url);
}

els.token.value = state.token;
els.token.addEventListener("input", () => {
  state.token = els.token.value.trim();
  localStorage.setItem("docflow_token", state.token);
});
els.token.addEventListener("change", () => refreshHistory(true));
els.historyRefresh.addEventListener("click", () => refreshHistory(true));
els.historyMore.addEventListener("click", () => refreshHistory(false));
els.form.addEventListener("submit", (event) => {
  event.preventDefault();
  upload();
});
els.download.addEventListener("click", downloadJson);
els.approveBtn.addEventListener("click", () => setApproval("approved"));
els.rejectBtn.addEventListener("click", () => setApproval("rejected"));
refreshHistory(true);
