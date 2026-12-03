const TOKEN_KEY = "docflow_token";

const state = {
  token: localStorage.getItem(TOKEN_KEY) || "dev-token",
  templates: [],
  draft: null,
  busy: false,
};

const els = {
  token: document.getElementById("token"),
  documentType: document.getElementById("document-type"),
  profileHint: document.getElementById("profile-hint"),
  draftYear: document.getElementById("draft-year"),
  deadline: document.getElementById("deadline"),
  prompt: document.getElementById("prompt"),
  title: document.getElementById("title"),
  legalBases: document.getElementById("legal-bases"),
  extraRequirements: document.getElementById("extra-requirements"),
  executorName: document.getElementById("executor-name"),
  executorPhone: document.getElementById("executor-phone"),
  executorDepartment: document.getElementById("executor-department"),
  signerPosition: document.getElementById("signer-position"),
  signerName: document.getElementById("signer-name"),
  createForm: document.getElementById("create-form"),
  createBtn: document.getElementById("create-btn"),
  status: document.getElementById("status"),
  empty: document.getElementById("empty"),
  draft: document.getElementById("draft"),
  badgeStatus: document.getElementById("badge-status"),
  badgeVersion: document.getElementById("badge-version"),
  badgeType: document.getElementById("badge-type"),
  draftTitle: document.getElementById("draft-title"),
  pdfBtn: document.getElementById("pdf-btn"),
  jsonBtn: document.getElementById("json-btn"),
  missingBlock: document.getElementById("missing-block"),
  missingCount: document.getElementById("missing-count"),
  missingList: document.getElementById("missing-list"),
  answersBtn: document.getElementById("answers-btn"),
  legalBlock: document.getElementById("legal-block"),
  legalContext: document.getElementById("legal-context"),
  instruction: document.getElementById("instruction"),
  reviseBtn: document.getElementById("revise-btn"),
  jsonView: document.getElementById("json-view"),
};

const STATUS_LABELS = {
  ready: "Готов",
  needs_input: "Нужны уточнения",
  failed: "Ошибка",
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function setStatus(message, kind = "") {
  els.status.textContent = message;
  els.status.classList.toggle("error", kind === "error");
  els.status.classList.toggle("ok", kind === "ok");
}

function hasMissing() {
  return Boolean(state.draft?.payload?.missing_fields?.length);
}

function syncButtons() {
  els.createBtn.disabled = state.busy || state.templates.length === 0;
  els.pdfBtn.disabled = state.busy || !state.draft?.pdf_url;
  els.jsonBtn.disabled = state.busy || !state.draft;
  els.answersBtn.disabled = state.busy || !hasMissing();
  els.reviseBtn.disabled = state.busy || !state.draft;
}

function setBusy(busy) {
  state.busy = busy;
  syncButtons();
}

async function api(path, options = {}) {
  const headers = {
    "X-API-Token": state.token,
    ...(options.headers || {}),
  };
  if (options.body && !headers["Content-Type"]) {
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

async function loadTemplates() {
  setBusy(true);
  setStatus("Загружаю профили...");
  try {
    state.templates = await api("/api/v1/drafts/templates");
    els.documentType.innerHTML = state.templates
      .map(
        (profile) =>
          `<option value="${escapeHtml(profile.document_type)}">${escapeHtml(
            profile.label
          )}</option>`
      )
      .join("");
    renderProfileHint();
    setStatus(`Профилей: ${state.templates.length}`, "ok");
  } catch (error) {
    setStatus(`Ошибка загрузки профилей: ${error.message}`, "error");
    els.documentType.innerHTML = "";
  } finally {
    setBusy(false);
  }
}

function renderProfileHint() {
  const profile = state.templates.find(
    (item) => item.document_type === els.documentType.value
  );
  els.profileHint.textContent = profile
    ? `${profile.printed_kind} · издаёт: ${profile.issuer}`
    : "";
}

function optionalValue(input) {
  const value = input.value.trim();
  return value || null;
}

function buildCreatePayload() {
  const payload = {
    document_type: els.documentType.value,
    prompt: els.prompt.value.trim(),
  };
  const year = Number(els.draftYear.value);
  if (year) payload.draft_year = year;

  const optional = {
    deadline: els.deadline,
    title: els.title,
    legal_bases: els.legalBases,
    extra_requirements: els.extraRequirements,
    executor_name: els.executorName,
    executor_phone: els.executorPhone,
    executor_department: els.executorDepartment,
    signer_position: els.signerPosition,
    signer_name: els.signerName,
  };
  for (const [key, input] of Object.entries(optional)) {
    const value = optionalValue(input);
    if (value) payload[key] = value;
  }
  return payload;
}

async function createDraft(event) {
  event.preventDefault();
  if (state.busy) return;
  if (els.prompt.value.trim().length < 10) {
    setStatus("Опиши документ подробнее — минимум 10 символов.", "error");
    return;
  }

  setBusy(true);
  setStatus("Генерирую JSON и PDF. Это может занять до минуты...");
  try {
    state.draft = await api("/api/v1/drafts", {
      method: "POST",
      body: JSON.stringify(buildCreatePayload()),
    });
    renderDraft();
    setStatus("Проект готов.", "ok");
  } catch (error) {
    setStatus(`Ошибка: ${error.message}`, "error");
  } finally {
    setBusy(false);
  }
}

function renderDraft() {
  const draft = state.draft;
  els.empty.classList.toggle("hidden", Boolean(draft));
  els.draft.classList.toggle("hidden", !draft);
  if (!draft) {
    syncButtons();
    return;
  }

  const status = draft.status || "needs_input";
  els.badgeStatus.textContent = STATUS_LABELS[status] || status;
  els.badgeStatus.className = `badge ${status}`;
  els.badgeVersion.textContent = `v${draft.version}`;
  const profile = state.templates.find(
    (item) => item.document_type === draft.document_type
  );
  els.badgeType.textContent = profile?.label || draft.document_type;
  els.draftTitle.textContent =
    draft.payload?.title || draft.title || "Проект без заголовка";

  const missing = draft.payload?.missing_fields || [];
  els.missingCount.textContent = missing.length ? `(${missing.length})` : "";
  els.missingBlock.classList.toggle("hidden", missing.length === 0);
  els.missingList.innerHTML = missing
    .map(
      (item) => `
        <div class="missing-item">
          <div class="path">${escapeHtml(item.path)}</div>
          <div class="question">${escapeHtml(item.question)}</div>
          <input data-path="${escapeHtml(item.path)}" placeholder="Ответ..." />
        </div>`
    )
    .join("");

  els.jsonView.textContent = JSON.stringify(draft.payload, null, 2);
  renderLegalContext(draft.payload?.legal_context);
  syncButtons();
}

function renderLegalContext(context) {
  if (!context) {
    els.legalBlock.classList.add("hidden");
    return;
  }
  els.legalBlock.classList.remove("hidden");

  const parts = [];
  const references = context.references || [];
  if (references.length) {
    parts.push('<div class="legal-title">Ссылки из запроса</div>');
    for (const check of references) {
      const reference = check.reference || {};
      const label =
        reference.raw ||
        reference.title ||
        reference.number ||
        reference.act_type ||
        "без реквизитов";
      const status = check.status || "not_found";
      const statusLabel =
        status === "found"
          ? "Найден"
          : status === "similar"
            ? "Похожие"
            : "Не найден";
      parts.push(
        `<div class="legal-item ${escapeHtml(status)}">
          <div class="legal-status">${escapeHtml(statusLabel)}</div>
          <div class="legal-ref">${escapeHtml(label)}</div>
          ${check.matched_act ? actHtml(check.matched_act) : ""}
          ${(check.similar_acts || []).map(actHtml).join("")}
          ${check.note ? `<div class="act-meta">${escapeHtml(check.note)}</div>` : ""}
        </div>`
      );
    }
  }

  const similar = context.similar_acts || [];
  if (similar.length) {
    parts.push('<div class="legal-title">Похожие акты в реестре</div>');
    parts.push(`<div class="legal-item similar">${similar.map(actHtml).join("")}</div>`);
  }

  if ((context.notes || []).length) {
    parts.push(
      `<ul class="legal-notes">${context.notes
        .map((note) => `<li>${escapeHtml(note)}</li>`)
        .join("")}</ul>`
    );
  }

  if (!parts.length) {
    parts.push('<div class="hint">Проверка выполнена, совпадений нет.</div>');
  }
  els.legalContext.innerHTML = parts.join("");
}

function actHtml(act) {
  const meta = [act.act_type, act.number, act.date, act.issuer]
    .filter(Boolean)
    .map(escapeHtml)
    .join(" · ");
  const link = act.source_url
    ? `<a href="${escapeHtml(act.source_url)}" target="_blank" rel="noopener">источник</a>`
    : "";
  return `<div class="act">
    <div class="act-title">${escapeHtml(act.title)}</div>
    <div class="act-meta">${meta}</div>
    ${link}
  </div>`;
}

async function sendAnswers() {
  if (!state.draft || state.busy) return;
  const inputs = [...els.missingList.querySelectorAll("input[data-path]")];
  const answers = {};
  for (const input of inputs) {
    const value = input.value.trim();
    if (value) answers[input.dataset.path] = value;
  }
  if (Object.keys(answers).length === 0) {
    setStatus("Заполни хотя бы одно поле.", "error");
    return;
  }

  setBusy(true);
  setStatus("Отправляю ответы и обновляю проект...");
  try {
    state.draft = await api(`/api/v1/drafts/${state.draft.id}/answers`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    });
    renderDraft();
    setStatus("Ответы приняты.", "ok");
  } catch (error) {
    setStatus(`Ошибка: ${error.message}`, "error");
  } finally {
    setBusy(false);
  }
}

async function reviseDraft() {
  if (!state.draft || state.busy) return;
  const instruction = els.instruction.value.trim();
  if (instruction.length < 3) {
    setStatus("Напиши, что именно изменить.", "error");
    return;
  }

  setBusy(true);
  setStatus("Дорабатываю проект...");
  try {
    state.draft = await api(`/api/v1/drafts/${state.draft.id}`, {
      method: "PATCH",
      body: JSON.stringify({ instruction }),
    });
    els.instruction.value = "";
    renderDraft();
    setStatus("Новая версия готова.", "ok");
  } catch (error) {
    setStatus(`Ошибка: ${error.message}`, "error");
  } finally {
    setBusy(false);
  }
}

async function downloadPdf() {
  if (!state.draft?.pdf_url || state.busy) return;
  setBusy(true);
  setStatus("Скачиваю PDF...");
  try {
    const response = await fetch(state.draft.pdf_url, {
      headers: { "X-API-Token": state.token },
    });
    if (!response.ok) {
      let message = `HTTP ${response.status}`;
      try {
        const data = await response.json();
        message = data.message || data.detail || message;
      } catch {
        // ignore
      }
      throw new Error(message);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${state.draft.document_type}-${state.draft.id}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    setStatus("PDF скачан.", "ok");
  } catch (error) {
    setStatus(`Ошибка: ${error.message}`, "error");
  } finally {
    setBusy(false);
  }
}

function downloadJson() {
  if (!state.draft) return;
  const blob = new Blob([JSON.stringify(state.draft.payload, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${state.draft.document_type}-${state.draft.id}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

els.token.value = state.token;
els.draftYear.value = new Date().getFullYear();
els.token.addEventListener("change", async () => {
  state.token = els.token.value.trim();
  localStorage.setItem(TOKEN_KEY, state.token);
  await loadTemplates();
});
els.documentType.addEventListener("change", renderProfileHint);
els.createForm.addEventListener("submit", createDraft);
els.answersBtn.addEventListener("click", sendAnswers);
els.reviseBtn.addEventListener("click", reviseDraft);
els.pdfBtn.addEventListener("click", downloadPdf);
els.jsonBtn.addEventListener("click", downloadJson);

loadTemplates();
