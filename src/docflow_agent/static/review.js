const state = {
  token: localStorage.getItem("docflow_token") || "dev-token",
  report: null,
  filter: "",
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
  summary: document.getElementById("summary"),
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
  renderSummary();
  renderReferences();
  renderFindings();
  renderRecommendations();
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

function renderReferences() {
  const items = state.report.references || [];
  els.referencesPanel.hidden = false;
  if (!items.length) {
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
  els.references.innerHTML = items
    .map((item) => {
      const status = item.found_in_registry ? "found" : "not_found";
      const cls = status === "found" ? "info" : "major";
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
          </div>
          ${item.title ? `<p>${escapeHtml(item.title)}</p>` : ""}
          ${item.issuer ? `<p class="muted">${escapeHtml(item.issuer)}</p>` : ""}
          ${item.source ? `<p class="muted">Источник: ${escapeHtml(item.source)}</p>` : ""}
          ${item.notes ? `<p class="muted">${escapeHtml(item.notes)}</p>` : ""}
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
        </li>`;
    })
    .join("");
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
els.form.addEventListener("submit", (event) => {
  event.preventDefault();
  upload();
});
els.download.addEventListener("click", downloadJson);
