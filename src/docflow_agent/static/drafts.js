const TOKEN_KEY = "docflow_token";

const state = {
  token: localStorage.getItem(TOKEN_KEY) || "dev-token",
  templates: [],
  subtypes: [],
  draft: null,
  busy: false,
  exampleText: "",
  exampleFilename: "",
  basisDocuments: [],
  ws: null,
  wsConnected: false,
  pressReleases: [],
};

const els = {
  token: document.getElementById("token"),
  documentType: document.getElementById("document-type"),
  profileHint: document.getElementById("profile-hint"),
  draftSubtype: document.getElementById("draft-subtype"),
  subtypeHint: document.getElementById("subtype-hint"),
  draftYear: document.getElementById("draft-year"),
  documentDate: document.getElementById("document-date"),
  registrationNumber: document.getElementById("registration-number"),
  place: document.getElementById("place"),
  deadline: document.getElementById("deadline"),
  preamble: document.getElementById("preamble"),
  body: document.getElementById("body"),
  conclusion: document.getElementById("conclusion"),
  exampleFile: document.getElementById("example-file"),
  exampleHint: document.getElementById("example-hint"),
  exampleClear: document.getElementById("example-clear"),
  basisFile: document.getElementById("basis-file"),
  basisHint: document.getElementById("basis-hint"),
  basisDocuments: document.getElementById("basis-documents"),
  title: document.getElementById("title"),
  executorName: document.getElementById("executor-name"),
  executorPhone: document.getElementById("executor-phone"),
  executorDepartment: document.getElementById("executor-department"),
  signerPosition: document.getElementById("signer-position"),
  signerName: document.getElementById("signer-name"),
  createForm: document.getElementById("create-form"),
  createBtn: document.getElementById("create-btn"),
  status: document.getElementById("status"),
  genProgress: document.getElementById("gen-progress"),
  genBar: document.getElementById("gen-bar-fill"),
  genLabel: document.getElementById("gen-label"),
  wsStatus: document.getElementById("ws-status"),
  empty: document.getElementById("empty"),
  draft: document.getElementById("draft"),
  badgeStatus: document.getElementById("badge-status"),
  badgeVersion: document.getElementById("badge-version"),
  badgeType: document.getElementById("badge-type"),
  draftTitle: document.getElementById("draft-title"),
  readiness: document.getElementById("readiness"),
  pdfBtn: document.getElementById("pdf-btn"),
  docxBtn: document.getElementById("docx-btn"),
  jsonBtn: document.getElementById("json-btn"),
  missingBlock: document.getElementById("missing-block"),
  missingCount: document.getElementById("missing-count"),
  missingList: document.getElementById("missing-list"),
  answersBtn: document.getElementById("answers-btn"),
  flagsBlock: document.getElementById("flags-block"),
  flagsCount: document.getElementById("flags-count"),
  flagsList: document.getElementById("flags-list"),
  legalBlock: document.getElementById("legal-block"),
  legalContext: document.getElementById("legal-context"),
  instruction: document.getElementById("instruction"),
  reviseBtn: document.getElementById("revise-btn"),
  jsonView: document.getElementById("json-view"),
  pressTone: document.getElementById("press-tone"),
  pressGenerate: document.getElementById("press-generate"),
  pressCopy: document.getElementById("press-copy"),
  pressInstruction: document.getElementById("press-instruction"),
  pressHint: document.getElementById("press-hint"),
  pressList: document.getElementById("press-list"),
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
  els.docxBtn.disabled = state.busy || !state.draft?.docx_url;
  els.jsonBtn.disabled = state.busy || !state.draft;
  els.answersBtn.disabled = state.busy || !hasMissing();
  els.reviseBtn.disabled = state.busy || !state.draft;
  els.exampleFile.disabled = state.busy;
  els.basisFile.disabled = state.busy;
  els.basisDocuments.disabled =
    state.busy || state.basisDocuments.length === 0;
  els.pressGenerate.disabled = state.busy || !state.draft;
  els.pressCopy.disabled =
    state.busy || (state.pressReleases || []).length === 0;
}

function setBusy(busy) {
  state.busy = busy;
  syncButtons();
}

function setProgress(percent, message, isError = false) {
  const value = Math.max(0, Math.min(100, Number(percent) || 0));
  els.genProgress.classList.remove("hidden");
  els.genBar.style.width = `${value}%`;
  els.genLabel.textContent = `${value}% — ${message || ""}`;
  els.genLabel.classList.toggle("error", isError);
}

function setWsBadge(text, mode = "") {
  els.wsStatus.textContent = text;
  els.wsStatus.className = `ws-status ${mode}`;
}

function draftsWsUrl() {
  const protocol = location.protocol === "https:" ? "wss" : "ws";
  return `${protocol}://${location.host}/api/v1/drafts/ws?token=${encodeURIComponent(
    state.token
  )}`;
}

function connectDraftsWs() {
  if (state.ws) {
    state.ws.close();
    state.ws = null;
  }
  setWsBadge("WS: подключение...");
  const ws = new WebSocket(draftsWsUrl());
  state.ws = ws;

  ws.onopen = () => {
    state.wsConnected = true;
    setWsBadge("WS: онлайн", "online");
  };

  ws.onmessage = (event) => {
    let payload;
    try {
      payload = JSON.parse(event.data);
    } catch {
      return;
    }
    handleDraftsWs(payload);
  };

  ws.onerror = () => {
    setWsBadge("WS: ошибка", "error");
  };

  ws.onclose = (event) => {
    state.wsConnected = false;
    state.ws = null;
    setWsBadge("WS: выкл");
    setBusy(false);
    if (event.code === 1008) {
      setStatus("WebSocket: неверный API-токен", "error");
    }
  };
}

function sendDraftsWs(payload) {
  if (!state.ws || state.ws.readyState !== WebSocket.OPEN) {
    return false;
  }
  state.ws.send(JSON.stringify(payload));
  return true;
}

function handleDraftsWs(payload) {
  switch (payload.type) {
    case "generation_started":
      setBusy(true);
      setProgress(0, "Запуск");
      setStatus("Генерация через WebSocket...");
      break;
    case "generation_progress":
      setProgress(payload.percent, payload.message);
      break;
    case "generation_done":
      state.draft = payload.draft;
      setProgress(100, "Готово");
      setBusy(false);
      renderDraft();
      setStatus("Проект готов.", "ok");
      break;
    case "generation_error":
      setProgress(100, payload.message, true);
      setBusy(false);
      setStatus(`Ошибка: ${payload.message}`, "error");
      break;
    case "pong":
      break;
    default:
      break;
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
    await loadSubtypes();
    setStatus(`Профилей: ${state.templates.length}`, "ok");
  } catch (error) {
    setStatus(`Ошибка загрузки профилей: ${error.message}`, "error");
    els.documentType.innerHTML = "";
  } finally {
    setBusy(false);
  }
}

async function loadSubtypes() {
  const documentType = els.documentType.value;
  if (!documentType) return;
  try {
    const items = await api(
      `/api/v1/drafts/templates/subtypes?document_type=${encodeURIComponent(
        documentType
      )}`
    );
    state.subtypes = items;
    els.draftSubtype.innerHTML =
      '<option value="">Не использовать подтип</option>' +
      items
        .map(
          (item) =>
            `<option value="${escapeHtml(item.id)}">${escapeHtml(
              item.label
            )}</option>`
        )
        .join("");
  } catch (error) {
    state.subtypes = [];
    els.draftSubtype.innerHTML =
      '<option value="">Не использовать подтип</option>';
    els.subtypeHint.textContent = `Не удалось загрузить подтипы: ${error.message}`;
    return;
  }
  renderSubtypeHint();
}

const SUBTYPE_SUPPORT_LABELS = {
  strong: "подтверждён корпусом",
  medium: "частично подтверждён корпусом",
  weak: "слабо подтверждён корпусом",
  none: "требует ручной юридической проверки",
};

function renderSubtypeHint() {
  const subtype = state.subtypes.find(
    (item) => item.id === els.draftSubtype.value
  );
  if (!subtype) {
    els.subtypeHint.textContent =
      "Подтип задаёт структуру и типовые пункты, а ИИ заполняет его по вашему тексту.";
    return;
  }
  const support = SUBTYPE_SUPPORT_LABELS[subtype.support] || "требует проверки";
  els.subtypeHint.textContent = `${subtype.label} · ${support}`;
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
    preamble: els.preamble.value.trim(),
    body: els.body.value.trim(),
    conclusion: els.conclusion.value.trim(),
  };
  if (els.draftSubtype.value) payload.subtype = els.draftSubtype.value;
  const year = Number(els.draftYear.value);
  if (year) payload.draft_year = year;

  const optional = {
    document_date: els.documentDate,
    registration_number: els.registrationNumber,
    place: els.place,
    deadline: els.deadline,
    title: els.title,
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
  if (state.exampleText) payload.example_text = state.exampleText;
  const basisIds = Array.from(els.basisDocuments.selectedOptions)
    .map((option) => option.value)
    .filter(Boolean);
  if (basisIds.length) payload.basis_document_ids = basisIds;
  return payload;
}

async function uploadExample() {
  const file = els.exampleFile.files?.[0];
  if (!file) return;
  els.exampleFile.disabled = true;
  els.exampleHint.textContent = `Читаю пример ${file.name}...`;
  try {
    const formData = new FormData();
    formData.append("file", file);
    const result = await api("/api/v1/drafts/example", {
      method: "POST",
      body: formData,
    });
    state.exampleText = result.text;
    state.exampleFilename = result.filename;
    els.exampleHint.textContent = `${result.filename} · ${result.chars} символов`;
    els.exampleClear.hidden = false;
    setStatus("Пример документа загружен.", "ok");
  } catch (error) {
    state.exampleText = "";
    state.exampleFilename = "";
    els.exampleHint.textContent = `Не удалось прочитать пример: ${error.message}`;
    els.exampleClear.hidden = true;
  } finally {
    els.exampleFile.disabled = false;
  }
}

function clearExample() {
  state.exampleText = "";
  state.exampleFilename = "";
  els.exampleFile.value = "";
  els.exampleHint.textContent =
    "PDF, DOCX, TXT или MD. Факты из примера не переносятся в проект.";
  els.exampleClear.hidden = true;
}

function renderBasisDocuments(selectedIds = null) {
  const selected = new Set(
    selectedIds || Array.from(els.basisDocuments.selectedOptions).map((item) => item.value)
  );
  if (!state.basisDocuments.length) {
    els.basisDocuments.innerHTML =
      '<option disabled>В библиотеке пока нет загруженных документов</option>';
    els.basisDocuments.disabled = true;
    return;
  }
  els.basisDocuments.disabled = state.busy;
  els.basisDocuments.innerHTML = state.basisDocuments
    .map((item) => {
      const number = item.number ? ` № ${item.number}` : "";
      const date = item.document_date ? ` · ${item.document_date}` : "";
      return `<option value="${escapeHtml(item.id)}">${escapeHtml(
        item.title
      )}${escapeHtml(number)}${escapeHtml(date)}</option>`;
    })
    .join("");
  for (const option of els.basisDocuments.options) {
    option.selected = selected.has(option.value);
  }
}

async function loadBasisDocuments(selectedIds = null) {
  try {
    const data = await api(
      "/api/v1/documents?source=user_upload&limit=100&offset=0"
    );
    state.basisDocuments = data.items || [];
    renderBasisDocuments(selectedIds);
  } catch (error) {
    state.basisDocuments = [];
    renderBasisDocuments();
    els.basisHint.textContent = `Не удалось загрузить библиотеку: ${error.message}`;
  }
}

async function uploadBasisDocument() {
  const file = els.basisFile.files?.[0];
  if (!file) return;
  els.basisFile.disabled = true;
  els.basisHint.textContent = `Читаю и сохраняю ${file.name}...`;
  try {
    const formData = new FormData();
    formData.append("file", file);
    const uploaded = await api("/api/v1/documents/upload", {
      method: "POST",
      body: formData,
    });
    const selected = new Set(
      Array.from(els.basisDocuments.selectedOptions).map((item) => item.value)
    );
    selected.add(uploaded.id);
    await loadBasisDocuments(Array.from(selected));
    els.basisHint.textContent = `${uploaded.title} · сохранён в библиотеке`;
    setStatus("Документ-основание загружен.", "ok");
  } catch (error) {
    els.basisHint.textContent = `Не удалось загрузить документ: ${error.message}`;
  } finally {
    els.basisFile.disabled = false;
    els.basisFile.value = "";
  }
}

async function createDraft(event) {
  event.preventDefault();
  if (state.busy) return;
  if (
    els.preamble.value.trim().length < 10 ||
    els.body.value.trim().length < 10 ||
    els.conclusion.value.trim().length < 10
  ) {
    setStatus(
      "Заполни преамбулу, суть и заключение — это обязательные части документа.",
      "error"
    );
    return;
  }
  if (sendDraftsWs({ action: "generate", payload: buildCreatePayload() })) {
    setBusy(true);
    setStatus("Генерация через WebSocket...");
    return;
  }

  setBusy(true);
  setProgress(0, "Генерация через HTTP");
  setStatus("Генерирую JSON и PDF. Это может занять до минуты...");
  try {
    state.draft = await api("/api/v1/drafts", {
      method: "POST",
      body: JSON.stringify(buildCreatePayload()),
    });
    setProgress(100, "Готово");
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
    els.readiness.classList.add("hidden");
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

  renderReviewFlags(draft.payload?.review_flags);
  renderReadiness(draft);
  els.jsonView.textContent = JSON.stringify(draft.payload, null, 2);
  renderLegalContext(draft.payload?.legal_context);
  syncButtons();
  void loadPressReleases();
}

function renderReviewFlags(flags) {
  const items = flags || [];
  els.flagsCount.textContent = items.length ? `(${items.length})` : "";
  els.flagsBlock.classList.toggle("hidden", items.length === 0);
  els.flagsList.innerHTML = items
    .map(
      (flag) => `<div class="flag-item ${flag.resolved ? "resolved" : ""}">
        <div class="flag-code">${escapeHtml(flag.code)}</div>
        <div class="flag-message">${escapeHtml(flag.message)}</div>
      </div>`
    )
    .join("");
}

function renderReadiness(draft) {
  els.pdfBtn.textContent = "Скачать PDF";
  if (!draft) {
    els.readiness.classList.add("hidden");
    return;
  }
  const flags = draft.payload?.review_flags || [];
  const requiresRevision = flags.some(
    (flag) => flag.code === "DRAFT_REQUIRES_REVISION"
  );
  const neutral = flags.some(
    (flag) => flag.code === "NEUTRAL_BOILERPLATE_USED"
  );
  if (requiresRevision) {
    els.readiness.className = "readiness";
    els.readiness.textContent =
      "PDF и Word сформированы как черновик: остались блокирующие замечания.";
  } else if (neutral) {
    els.readiness.className = "readiness info";
    els.readiness.textContent =
      "Документ дополнен нейтральными официальными формулировками. Проверьте содержание перед подписанием.";
  } else {
    els.readiness.classList.add("hidden");
    return;
  }
  els.readiness.classList.remove("hidden");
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
            : status === "ai_suggested"
              ? "ИИ-предложение"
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

function pressToneLabel(tone) {
  return tone === "social" ? "Для соцсетей" : "Официальный";
}

function pressReleaseText(release) {
  const data = release.payload || {};
  const lines = [];
  if (data.headline) lines.push(data.headline);
  if (data.lead) lines.push("", data.lead);
  for (const paragraph of data.body || []) lines.push("", paragraph);
  if ((data.key_facts || []).length) {
    lines.push("", "Что важно:");
    for (const fact of data.key_facts) lines.push(`— ${fact}`);
  }
  if (data.quote?.text) {
    lines.push("", `«${data.quote.text}»`);
    const signature = [data.quote.position, data.quote.author]
      .filter(Boolean)
      .join(", ");
    if (signature) lines.push(`— ${signature}`);
  }
  if (data.contacts) {
    const parts = [
      data.contacts.department,
      data.contacts.name,
      data.contacts.phone,
      data.contacts.email,
    ].filter(Boolean);
    if (parts.length) lines.push("", `Контакты: ${parts.join(", ")}`);
  }
  if ((data.hashtags || []).length) lines.push("", data.hashtags.join(" "));
  return lines.join("\n").trim();
}

function renderPressReleases() {
  const releases = state.pressReleases || [];
  els.pressCopy.disabled = state.busy || releases.length === 0;
  if (!releases.length) {
    els.pressList.innerHTML =
      '<div class="hint">Пресс-релиз ещё не подготовлен.</div>';
    return;
  }

  els.pressList.innerHTML = releases
    .map((release) => {
      const data = release.payload || {};
      const stale = release.is_stale
        ? '<span class="press-stale">Устарел после доработки</span>'
        : "";
      const body = (data.body || [])
        .map((paragraph) => `<p>${escapeHtml(paragraph)}</p>`)
        .join("");
      const facts = (data.key_facts || []).length
        ? `<div class="press-section">
            <div class="press-section-title">Что важно</div>
            <ul>${data.key_facts
              .map((fact) => `<li>${escapeHtml(fact)}</li>`)
              .join("")}</ul>
          </div>`
        : "";
      const quote = data.quote?.text
        ? `<blockquote>${escapeHtml(data.quote.text)}
            <footer>${escapeHtml(
              [data.quote.position, data.quote.author]
                .filter(Boolean)
                .join(", ")
            )}</footer>
          </blockquote>`
        : "";
      const contactParts = data.contacts
        ? [
            data.contacts.department,
            data.contacts.name,
            data.contacts.phone,
            data.contacts.email,
          ]
            .filter(Boolean)
            .map(escapeHtml)
        : [];
      const contacts = contactParts.length
        ? `<div class="press-section">
            <div class="press-section-title">Контакты</div>
            <div class="press-contacts">${contactParts.join(" · ")}</div>
          </div>`
        : "";
      const tags = (data.hashtags || []).length
        ? `<div class="press-tags">${data.hashtags
            .map((tag) => `<span>${escapeHtml(tag)}</span>`)
            .join("")}</div>`
        : "";
      const missing = (data.missing_info || []).length
        ? `<div class="press-section press-missing">
            <div class="press-section-title">Не хватает для публикации</div>
            <ul>${data.missing_info
              .map((item) => `<li>${escapeHtml(item)}</li>`)
              .join("")}</ul>
          </div>`
        : "";

      return `<article class="press-card">
        <div class="press-card-head">
          <span class="press-tone">${escapeHtml(
            pressToneLabel(release.tone)
          )}</span>
          ${stale}
          <span class="press-version">черновик v${
            release.source_draft_version
          }</span>
          <button class="btn btn-small" type="button"
            data-press-copy="${escapeHtml(release.id)}">Копировать</button>
        </div>
        <h4>${escapeHtml(data.headline)}</h4>
        <p class="press-lead">${escapeHtml(data.lead)}</p>
        <div class="press-body">${body}</div>
        ${facts}
        ${quote}
        ${contacts}
        ${tags}
        ${missing}
      </article>`;
    })
    .join("");
}

async function loadPressReleases() {
  const draftId = state.draft?.id;
  if (!draftId) {
    state.pressReleases = [];
    renderPressReleases();
    return;
  }
  try {
    const releases = await api(
      `/api/v1/drafts/${draftId}/press-releases`
    );
    if (state.draft?.id !== draftId) return;
    state.pressReleases = releases;
  } catch (error) {
    if (state.draft?.id !== draftId) return;
    state.pressReleases = [];
    els.pressHint.textContent = `Не удалось загрузить пресс-релизы: ${error.message}`;
  }
  renderPressReleases();
}

async function generatePressRelease() {
  if (!state.draft || state.busy) return;
  const tone = els.pressTone.value;
  const instruction = els.pressInstruction.value.trim();
  setBusy(true);
  els.pressHint.textContent = "Готовлю пресс-релиз через LLM...";
  try {
    const body = { tone };
    if (instruction) body.instruction = instruction;
    const release = await api(
      `/api/v1/drafts/${state.draft.id}/press-releases`,
      {
        method: "POST",
        body: JSON.stringify(body),
      }
    );
    state.pressReleases = [
      release,
      ...state.pressReleases.filter((item) => item.tone !== release.tone),
    ];
    els.pressInstruction.value = "";
    els.pressHint.textContent = "Пресс-релиз готов.";
    renderPressReleases();
    setStatus("Пресс-релиз готов.", "ok");
  } catch (error) {
    els.pressHint.textContent = `Ошибка: ${error.message}`;
    setStatus(`Ошибка пресс-релиза: ${error.message}`, "error");
  } finally {
    setBusy(false);
  }
}

async function copyToClipboard(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.appendChild(area);
  area.select();
  document.execCommand("copy");
  area.remove();
}

async function copyPressRelease(release) {
  try {
    await copyToClipboard(pressReleaseText(release));
    setStatus("Пресс-релиз скопирован.", "ok");
  } catch (error) {
    setStatus(`Не удалось скопировать: ${error.message}`, "error");
  }
}

function copySelectedPressRelease() {
  const tone = els.pressTone.value;
  const release =
    (state.pressReleases || []).find((item) => item.tone === tone) ||
    (state.pressReleases || [])[0];
  if (release) void copyPressRelease(release);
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

  if (
    state.draft &&
    sendDraftsWs({
      action: "answers",
      draft_id: state.draft.id,
      answers,
    })
  ) {
    setBusy(true);
    setStatus("Отправляю ответы через WebSocket...");
    return;
  }

  setBusy(true);
  setProgress(0, "Отправка ответов через HTTP");
  setStatus("Отправляю ответы и обновляю проект...");
  try {
    state.draft = await api(`/api/v1/drafts/${state.draft.id}/answers`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    });
    setProgress(100, "Готово");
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

  if (
    state.draft &&
    sendDraftsWs({
      action: "revise",
      draft_id: state.draft.id,
      instruction,
    })
  ) {
    setBusy(true);
    setStatus("Доработка через WebSocket...");
    return;
  }

  setBusy(true);
  setProgress(0, "Доработка через HTTP");
  setStatus("Дорабатываю проект...");
  try {
    state.draft = await api(`/api/v1/drafts/${state.draft.id}`, {
      method: "PATCH",
      body: JSON.stringify({ instruction }),
    });
    els.instruction.value = "";
    setProgress(100, "Готово");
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

async function downloadDocx() {
  if (!state.draft?.docx_url || state.busy) return;
  setBusy(true);
  setStatus("Скачиваю Word...");
  try {
    const response = await fetch(state.draft.docx_url, {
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
    link.download = `${state.draft.document_type}-${state.draft.id}.docx`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    setStatus("Word скачан.", "ok");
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
els.place.value = "Калининград";
els.token.addEventListener("change", async () => {
  state.token = els.token.value.trim();
  localStorage.setItem(TOKEN_KEY, state.token);
  await loadTemplates();
  await loadBasisDocuments();
  connectDraftsWs();
});
els.documentType.addEventListener("change", () => {
  renderProfileHint();
  void loadSubtypes();
});
els.draftSubtype.addEventListener("change", renderSubtypeHint);
els.createForm.addEventListener("submit", createDraft);
els.answersBtn.addEventListener("click", sendAnswers);
els.reviseBtn.addEventListener("click", reviseDraft);
els.pdfBtn.addEventListener("click", downloadPdf);
els.docxBtn.addEventListener("click", downloadDocx);
els.jsonBtn.addEventListener("click", downloadJson);
els.exampleFile.addEventListener("change", uploadExample);
els.exampleClear.addEventListener("click", clearExample);
els.basisFile.addEventListener("change", uploadBasisDocument);
els.pressGenerate.addEventListener("click", generatePressRelease);
els.pressCopy.addEventListener("click", copySelectedPressRelease);
els.pressList.addEventListener("click", (event) => {
  const button = event.target.closest("[data-press-copy]");
  if (!button) return;
  const release = (state.pressReleases || []).find(
    (item) => item.id === button.dataset.pressCopy
  );
  if (release) void copyPressRelease(release);
});

loadTemplates();
loadBasisDocuments();
connectDraftsWs();
