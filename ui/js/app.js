/* ==========================================================================
   ATLAS — UI (search-first, local-first)
   Endpoints e IDs preservados do backend Python (ver docs/ARCHITECTURE.md).
   ========================================================================== */

let currentSessionId = null;
let searchDebounceTimer = null;
const atlasToken = readAtlasToken();

document.addEventListener("DOMContentLoaded", () => {
  initTabs();
  initTheme();
  initChatSessions();
  initInstantSearch();
  initEventListeners();
  loadMeta();
  loadCatalog();
  loadGlossary();
});

// --- Abas (genérico por data-tab) ---
function initTabs() {
  const tabs = document.querySelectorAll(".nav-tab[data-tab]");
  const panes = document.querySelectorAll(".view-pane");

  tabs.forEach(tab => {
    tab.addEventListener("click", () => {
      const target = tab.getAttribute("data-tab");

      tabs.forEach(t => t.classList.remove("active"));
      panes.forEach(p => p.classList.remove("active"));

      tab.classList.add("active");
      const activePane = document.getElementById(target);
      if (activePane) activePane.classList.add("active");

      if (target === "docs-view") loadCatalog();
    });
  });
}

// --- Tema (dark-first, persistido) ---
function setTheme(theme) {
  const light = theme === "light";
  document.body.classList.toggle("theme-light", light);
  document.body.classList.toggle("theme-dark", !light);
  try { localStorage.setItem("atlas-theme", theme); } catch (e) { /* ignore */ }

  const moon = document.getElementById("theme-icon-moon");
  const sun = document.getElementById("theme-icon-sun");
  const text = document.getElementById("theme-text");
  if (moon) moon.classList.toggle("hidden", light);
  if (sun) sun.classList.toggle("hidden", !light);
  if (text) text.textContent = light ? "Tema escuro" : "Tema claro";
  const toggle = document.getElementById("btn-toggle-theme");
  if (toggle) toggle.setAttribute("aria-pressed", light ? "true" : "false");

  const toDark = document.getElementById("btn-theme-dark");
  const toLight = document.getElementById("btn-theme-light");
  if (toDark) toDark.setAttribute("aria-checked", light ? "false" : "true");
  if (toLight) toLight.setAttribute("aria-checked", light ? "true" : "false");
}

function initTheme() {
  let saved = "dark";
  try { saved = localStorage.getItem("atlas-theme") || "dark"; } catch (e) { /* ignore */ }
  setTheme(saved);

  const toggle = document.getElementById("btn-toggle-theme");
  if (toggle) {
    toggle.addEventListener("click", () => {
      setTheme(document.body.classList.contains("theme-dark") ? "light" : "dark");
    });
  }
  const toDark = document.getElementById("btn-theme-dark");
  const toLight = document.getElementById("btn-theme-light");
  if (toDark) toDark.addEventListener("click", () => setTheme("dark"));
  if (toLight) toLight.addEventListener("click", () => setTheme("light"));
}

// --- Versão e capacidades (fonte única: VERSION via /api/meta) ---
function updateLlmStatus(available, enabled) {
  const toggle = document.getElementById("toggle-deep-reasoning");
  const status = document.getElementById("llm-status");
  const pill = document.getElementById("model-status-pill");
  if (toggle) {
    toggle.disabled = !available;
    toggle.checked = available && enabled;
    toggle.title = available
      ? "Quando ativo, tenta raciocínio com o modelo GGUF local."
      : "Nenhum modelo GGUF em %LOCALAPPDATA%\\Atlas\\models — resposta extrativa.";
  }
  if (status) {
    if (!available) status.textContent = "Modelo local ausente — extrativo";
    else status.textContent = enabled ? "IA local solicitada" : "Modo extrativo rápido";
  }
  if (pill) {
    if (!available) {
      pill.textContent = "Modo extrativo";
      pill.title = "Nenhum modelo local detectado.";
    } else {
      pill.textContent = enabled ? "IA local" : "Modo extrativo";
      pill.title = enabled ? "Raciocínio local será tentado." : "Resposta extrativa com citações.";
    }
  }
}

async function loadMeta() {
  try {
    const res = await apiFetch("/api/meta");
    const data = await res.json();
    const label = "v" + (data.version || "…");
    const pill = document.getElementById("app-version");
    if (pill) pill.textContent = label;
    const settings = document.getElementById("settings-version");
    if (settings) settings.textContent = label + " · " + (data.app || "Atlas");
    const toggle = document.getElementById("toggle-deep-reasoning");
    updateLlmStatus(data.llm_available === true, toggle ? toggle.checked : false);
    if (data.pdf_available === false) {
      const status = document.getElementById("llm-status");
      void status;
    }
  } catch (err) {
    updateLlmStatus(false, false);
  }
}

// --- Listeners centrais ---
function initEventListeners() {
  const btnSend = document.getElementById("btn-send");
  const userInput = document.getElementById("user-input");

  btnSend.addEventListener("click", () => handleSendQuery());
  userInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSendQuery();
    }
  });

  // "/" foca o Atlas Search (search-first, keyboard-first)
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey) {
      const tag = (document.activeElement && document.activeElement.tagName) || "";
      if (tag !== "INPUT" && tag !== "TEXTAREA" && tag !== "SELECT") {
        e.preventDefault();
        document.getElementById("instant-search-input").focus();
      }
    }
  });

  document.getElementById("btn-new-chat").addEventListener("click", () => startNewChatSession());
  document.getElementById("btn-load-samples").addEventListener("click", handleLoadSamples);
  document.getElementById("btn-submit-upload").addEventListener("click", handleUploadCategory);
  document.getElementById("btn-copy-decision").addEventListener("click", copyFinalDecision);
  const llmToggle = document.getElementById("toggle-deep-reasoning");
  if (llmToggle) {
    llmToggle.addEventListener("change", () => {
      const pill = document.getElementById("model-status-pill");
      const available = !llmToggle.disabled;
      updateLlmStatus(available, llmToggle.checked);
      void pill;
    });
  }
  document.querySelectorAll(".suggestion-tag[data-suggestion]").forEach(button => {
    button.addEventListener("click", () => useSuggestion(button.dataset.suggestion));
  });
}

// --- Sessões (Recentes) ---
async function initChatSessions() {
  await loadSessionsList();
  if (!currentSessionId) {
    await startNewChatSession();
  }
}

async function loadSessionsList() {
  const container = document.getElementById("sessions-container");
  try {
    const res = await apiFetch("/api/chat-sessions");
    const data = await res.json();
    const sessions = data.sessions || [];

    if (!sessions.length) {
      container.innerHTML = `<div class="empty-state"><p>Nenhuma conversa salva.</p></div>`;
      return;
    }

    container.innerHTML = "";
    sessions.forEach(s => {
      const item = document.createElement("button");
      item.type = "button";
      item.className = "session-item" + (s.session_id === currentSessionId ? " active" : "");
      item.setAttribute("role", "listitem");
      const label = document.createElement("span");
      label.textContent = s.title;
      const del = document.createElement("span");
      del.className = "session-delete-btn";
      del.setAttribute("role", "button");
      del.setAttribute("tabindex", "0");
      del.setAttribute("title", "Excluir conversa");
      del.setAttribute("aria-label", "Excluir " + s.title);
      del.textContent = "✕";
      del.addEventListener("click", (ev) => { ev.stopPropagation(); deleteSession(s.session_id); });
      item.appendChild(label);
      item.appendChild(del);
      item.addEventListener("click", () => switchSession(s.session_id));
      container.appendChild(item);
    });
  } catch (err) {
    container.innerHTML = `<div class="text-danger">Erro ao carregar recentes.</div>`;
  }
}

function welcomeMessageHTML(text) {
  return `
    <div class="message-card bot-message">
      <div class="message-header">
        <span class="bot-badge">Atlas</span>
        <span class="message-time">Pronto</span>
      </div>
      <div class="message-body"><p>${escapeHtml(text)}</p></div>
    </div>`;
}

async function startNewChatSession() {
  try {
    const res = await apiFetch("/api/new-session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "Nova consulta" })
    });
    const data = await res.json();
    currentSessionId = data.session_id;

    document.getElementById("messages-list").innerHTML =
      welcomeMessageHTML("Nova consulta iniciada. Busque acima ou pergunte abaixo — indico documento, versão e trecho de cada resposta.");
    document.getElementById("final-decision-text").value = "";
    document.getElementById("inspector-content").innerHTML = `
      <div class="empty-state">
        <h4>Nenhuma consulta ativa</h4>
        <p>Consulte para ver documento, versão, item e relevância de cada fonte.</p>
      </div>`;

    loadSessionsList();
  } catch (err) {
    console.error("Erro ao criar nova sessão:", err);
  }
}

async function switchSession(sessionId) {
  currentSessionId = sessionId;
  await loadSessionsList();

  const msgContainer = document.getElementById("messages-list");
  msgContainer.innerHTML = `<div class="empty-state"><p>Carregando histórico…</p></div>`;

  try {
    const res = await apiFetch(`/api/chat-messages?session_id=${encodeURIComponent(sessionId)}`);
    const data = await res.json();
    const messages = data.messages || [];

    msgContainer.innerHTML = "";
    if (!messages.length) {
      msgContainer.innerHTML = welcomeMessageHTML("Conversa vazia. Envie sua pergunta abaixo.");
      return;
    }

    let lastDec = "";
    let lastCitations = [];

    messages.forEach(m => {
      appendRenderedMessage(m.sender, m.text, m.timestamp);
      if (m.final_decision) lastDec = m.final_decision;
      if (m.citations) lastCitations = m.citations;
    });

    if (lastDec) document.getElementById("final-decision-text").value = lastDec;
    if (lastCitations.length) renderInspectorCitations({ citations: lastCitations });
  } catch (err) {
    msgContainer.innerHTML = `<div class="text-danger">Erro ao carregar mensagens: ${escapeHtml(err.message)}</div>`;
  }
}

async function deleteSession(sessionId) {
  if (!confirm("Excluir esta conversa?")) return;
  try {
    await apiFetch("/api/delete-session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId })
    });
    if (currentSessionId === sessionId) {
      currentSessionId = null;
      startNewChatSession();
    } else {
      loadSessionsList();
    }
  } catch (err) {
    alert("Erro ao excluir conversa: " + err.message);
  }
}

// --- Atlas Search (busca instantânea) ---
function initInstantSearch() {
  const input = document.getElementById("instant-search-input");
  const dropdown = document.getElementById("instant-results-box");

  input.addEventListener("input", () => {
    clearTimeout(searchDebounceTimer);
    const q = input.value.trim();

    if (q.length < 2) {
      dropdown.classList.add("hidden");
      dropdown.innerHTML = "";
      return;
    }

    searchDebounceTimer = setTimeout(async () => {
      try {
        const res = await apiFetch(`/api/instant-search?q=${encodeURIComponent(q)}`);
        const data = await res.json();
        renderInstantSearchResults(data, dropdown);
      } catch (err) {
        console.error("Erro no Atlas Search:", err);
      }
    }, 250);
  });

  document.addEventListener("click", (e) => {
    if (!input.contains(e.target) && !dropdown.contains(e.target)) {
      dropdown.classList.add("hidden");
    }
  });
}

function renderInstantSearchResults(data, container) {
  const primaries = data.primary_matches || [];
  const snippets = data.snippet_matches || [];

  if (!primaries.length && !snippets.length) {
    container.innerHTML = `<div class="empty-state"><p>Nenhum resultado para “${escapeHtml(data.query)}”.</p></div>`;
    container.classList.remove("hidden");
    return;
  }

  container.innerHTML = "";
  const addLabel = (text) => {
    const div = document.createElement("div");
    div.className = "result-section-label";
    div.textContent = text;
    container.appendChild(div);
  };

  if (primaries.length) {
    addLabel("Documento correspondente");
    primaries.forEach(p => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "search-result-item";
      b.innerHTML = `<div class="search-res-title"></div><div class="search-res-snippet"></div>`;
      b.querySelector(".search-res-title").textContent = `${p.friendly_name} [${p.doc_code}]`;
      b.querySelector(".search-res-snippet").textContent = `${p.doc_title} (${p.version_label})`;
      b.addEventListener("click", () => selectSearchResult(p.friendly_name));
      container.appendChild(b);
    });
  }

  if (snippets.length) {
    addLabel("Ocorrências no texto");
    snippets.slice(0, 5).forEach(s => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "search-result-item";
      b.innerHTML = `<div class="search-res-title"></div><div class="search-res-snippet"></div>`;
      b.querySelector(".search-res-title").textContent = `${s.friendly_name} — ${s.section_title}`;
      b.querySelector(".search-res-snippet").innerHTML = highlightText(s.snippet, data.query);
      const q = `O que diz o item ${s.section_title} do ${s.friendly_name}?`;
      b.addEventListener("click", () => useSuggestion(q));
      container.appendChild(b);
    });
  }

  container.classList.remove("hidden");
}

function selectSearchResult(friendlyName) {
  document.getElementById("instant-results-box").classList.add("hidden");
  useSuggestion(`Quais as principais regras e limites definidos no ${friendlyName}?`);
}

function highlightText(text, query) {
  const safeText = escapeHtml(text);
  if (!query) return safeText;
  const safeQuery = escapeHtml(query);
  const escaped = safeQuery.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return safeText.replace(new RegExp(`(${escaped})`, "gi"), "<strong>$1</strong>");
}

// --- Sugestão rápida ---
function useSuggestion(text) {
  const input = document.getElementById("user-input");
  input.value = text;
  handleSendQuery();
}

// --- Consulta ---
async function handleSendQuery() {
  const input = document.getElementById("user-input");
  const filterSelect = document.getElementById("filter-doc-select");
  const incognito = document.getElementById("toggle-incognito").checked;
  const question = input.value.trim();

  if (!question) return;

  appendMessage("user", question);
  input.value = "";

  const loadingId = appendMessage("bot", "Consultando documentos e verificando parâmetros vigentes…");
  const deepReasoning = document.getElementById("toggle-deep-reasoning").checked;

  try {
    const res = await apiFetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        session_id: currentSessionId,
        save_history: !incognito,
        friendly_filter: filterSelect.value || null,
        use_llm: deepReasoning
      })
    });

    const data = await res.json();
    updateBotMessage(loadingId, data);
    renderInspectorCitations(data);

    if (data.final_decision) {
      document.getElementById("final-decision-text").value = data.final_decision;
    }
    if (!incognito) loadSessionsList();
  } catch (err) {
    updateBotMessage(loadingId, {
      answer: "Erro ao se comunicar com o motor local: " + err.message,
      citations: []
    });
  }
}

function appendMessage(sender, text) {
  const container = document.getElementById("messages-list");
  const msgId = "msg_" + Date.now();
  const div = document.createElement("div");
  div.className = `message-card ${sender}-message`;
  div.id = msgId;

  const timeStr = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const badge = sender === "bot" ? "Atlas" : "Você";
  const badgeClass = sender === "bot" ? "bot-badge" : "user-badge";

  const header = document.createElement("div");
  header.className = "message-header";
  const badgeEl = document.createElement("span");
  badgeEl.className = badgeClass;
  badgeEl.textContent = badge;
  const timeEl = document.createElement("span");
  timeEl.className = "message-time";
  timeEl.textContent = timeStr;
  const bodyEl = document.createElement("div");
  bodyEl.className = "message-body";
  bodyEl.innerHTML = formatMarkdown(text);

  header.appendChild(badgeEl);
  header.appendChild(timeEl);
  div.appendChild(header);
  div.appendChild(bodyEl);
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
  return msgId;
}

function appendRenderedMessage(sender, text, timestamp) {
  const container = document.getElementById("messages-list");
  const div = document.createElement("div");
  div.className = `message-card ${sender === "bot" ? "bot-message" : "user-message"}`;

  const timeStr = timestamp ? new Date(timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "";
  const badge = sender === "bot" ? "Atlas" : "Você";
  const badgeClass = sender === "bot" ? "bot-badge" : "user-badge";

  const header = document.createElement("div");
  header.className = "message-header";
  const badgeEl = document.createElement("span");
  badgeEl.className = badgeClass;
  badgeEl.textContent = badge;
  const timeEl = document.createElement("span");
  timeEl.className = "message-time";
  timeEl.textContent = timeStr;
  const bodyEl = document.createElement("div");
  bodyEl.className = "message-body";
  bodyEl.innerHTML = formatMarkdown(text);

  header.appendChild(badgeEl);
  header.appendChild(timeEl);
  div.appendChild(header);
  div.appendChild(bodyEl);
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
}

function updateBotMessage(msgId, data) {
  const msgEl = document.getElementById(msgId);
  if (!msgEl) return;

  const bodyEl = msgEl.querySelector(".message-body");
  bodyEl.innerHTML = formatMarkdown(data.answer);

  const consulted = data.active_normatives_consulted || [];
  if (data.citations && data.citations.length > 0) {
    const citFoot = document.createElement("div");
    citFoot.className = "citation-foot";
    citFoot.textContent = `Fontes verificadas: ${consulted.join(", ")} · ${data.processing_time_ms}ms`;
    bodyEl.appendChild(citFoot);
  }
}

function renderInspectorCitations(data) {
  const container = document.getElementById("inspector-content");
  const citations = data.citations || [];

  if (!citations.length) {
    container.innerHTML = `
      <div class="empty-state">
        <h4>Nenhum documento aplicável</h4>
        <p>A pergunta não encontrou correspondência nos documentos vigentes.</p>
      </div>`;
    return;
  }

  container.innerHTML = "";
  citations.forEach((c) => {
    const card = document.createElement("div");
    card.className = "citation-card";

    const head = document.createElement("div");
    head.className = "citation-head";
    const name = document.createElement("span");
    name.textContent = c.friendly_name || c.doc_code;
    const score = document.createElement("span");
    score.className = "citation-score";
    score.textContent = "Relevância: " + (c.score * 100).toFixed(0) + "% · " + (c.version_label || "");
    head.appendChild(name);
    head.appendChild(score);

    const section = document.createElement("div");
    section.className = "citation-section";
    section.textContent = (c.section_title || "Geral") + " · pág. " + (c.page_number || 1);

    const snippet = document.createElement("div");
    snippet.className = "citation-snippet";
    snippet.textContent = c.snippet;

    card.appendChild(head);
    card.appendChild(section);
    card.appendChild(snippet);
    container.appendChild(card);
  });
}

function copyFinalDecision() {
  const textarea = document.getElementById("final-decision-text");
  const btn = document.getElementById("btn-copy-decision");
  const text = textarea.value.trim();
  if (!text) {
    alert("Nenhuma decisão no quadro para copiar.");
    return;
  }
  const done = () => {
    const label = btn.querySelector("span");
    if (label) {
      const original = label.textContent;
      label.textContent = "Copiado";
      setTimeout(() => { label.textContent = original; }, 1600);
    }
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => {
      textarea.select();
      document.execCommand("copy");
      done();
    });
  } else {
    textarea.select();
    document.execCommand("copy");
    done();
  }
}

// --- Upload por categoria ---
async function handleUploadCategory() {
  const friendlyName = document.getElementById("up-friendly-name").value.trim();
  const code = document.getElementById("up-code").value.trim();
  const versionLabel = document.getElementById("up-version-label").value.trim();
  const effDate = document.getElementById("up-effective-date").value;
  const content = document.getElementById("up-content").value.trim();

  const progressBox = document.getElementById("upload-progress-box");
  const progressText = document.getElementById("progress-status-text");
  const progressFill = document.getElementById("progress-bar-fill");
  const statusBox = document.getElementById("upload-status-box");

  if (!friendlyName || !content) {
    alert("Informe ao menos a categoria e o conteúdo do documento.");
    return;
  }

  progressBox.classList.remove("hidden");
  statusBox.classList.add("hidden");

  progressFill.style.width = "25%";
  progressText.textContent = "1/4 · Lendo formatação…";

  setTimeout(async () => {
    progressFill.style.width = "50%";
    progressText.textContent = "2/4 · Verificando versão anterior da categoria…";

    try {
      const res = await apiFetch("/api/upload-category", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          friendly_name: friendlyName,
          code: code || friendlyName.toUpperCase().replace(/ /g, "_"),
          version_label: versionLabel || "v1 · Vigente",
          effective_date: effDate,
          content: content
        })
      });

      progressFill.style.width = "85%";
      progressText.textContent = "3/4 · Indexando trechos…";

      const data = await res.json();

      setTimeout(() => {
        progressFill.style.width = "100%";
        progressText.textContent = "4/4 · Concluído";

        let msg = `${data.message} (${data.total_chunks} trechos indexados).`;
        if (data.purged) {
          msg += ` Versão anterior (${data.purged.old_version_label}) removida.`;
        }

        statusBox.className = "status-result";
        statusBox.textContent = msg;
        statusBox.classList.remove("hidden");
        loadCatalog();
      }, 300);

    } catch (err) {
      progressText.textContent = "Erro na ingestão";
      statusBox.className = "status-result text-danger";
      statusBox.textContent = "Erro: " + err.message;
      statusBox.classList.remove("hidden");
    }
  }, 350);
}

// --- Biblioteca (Documentos) ---
async function loadCatalog() {
  const tbody = document.getElementById("catalog-table-body");
  const filterSelect = document.getElementById("filter-doc-select");

  try {
    const res = await apiFetch("/api/catalog?all=false");
    const data = await res.json();
    const docs = data.catalog || [];

    filterSelect.innerHTML = "";
    const defaultOpt = document.createElement("option");
    defaultOpt.value = "";
    defaultOpt.textContent = "Todas as categorias vigentes";
    filterSelect.appendChild(defaultOpt);
    docs.forEach(d => {
      const opt = document.createElement("option");
      opt.value = d.friendly_name;
      opt.textContent = `${d.friendly_name} [${d.code}]`;
      filterSelect.appendChild(opt);
    });

    if (!docs.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="text-center">Nenhum documento. Use “Carregar amostras”.</td></tr>`;
      return;
    }

    tbody.innerHTML = "";
    docs.forEach(d => {
      const tr = document.createElement("tr");
      const cells = [
        d.friendly_name, d.code, d.title,
        d.version_label, d.effective_date,
        String(d.total_chunks), d.file_type || ""
      ];
      cells.forEach((value, i) => {
        const td = document.createElement("td");
        if (i === 0) {
          const strong = document.createElement("strong");
          strong.textContent = value;
          td.appendChild(strong);
        } else if (i === 1 || i === 6) {
          const code = document.createElement("code");
          code.textContent = value;
          td.appendChild(code);
        } else {
          td.textContent = value;
        }
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="text-center text-danger">Erro: ${escapeHtml(err.message)}</td></tr>`;
  }
}

// --- Glossário operacional ---
async function loadGlossary() {
  const container = document.getElementById("glossary-container");
  try {
    const res = await apiFetch("/api/glossary");
    const data = await res.json();
    const glossary = data.glossary || {};

    container.innerHTML = "";
    Object.entries(glossary).forEach(([term, def]) => {
      const card = document.createElement("div");
      card.className = "glossary-card";
      const termEl = document.createElement("div");
      termEl.className = "glossary-term";
      termEl.textContent = term;
      const defEl = document.createElement("div");
      defEl.className = "glossary-def";
      defEl.textContent = def;
      card.appendChild(termEl);
      card.appendChild(defEl);
      container.appendChild(card);
    });
  } catch (err) {
    container.innerHTML = `<div class="empty-state"><p>Erro ao carregar glossário.</p></div>`;
  }
}

// --- Amostras ---
async function handleLoadSamples() {
  try {
    await apiFetch("/api/load-samples", { method: "POST" });
    alert("Documentos de demonstração carregados.");
    loadCatalog();
    startNewChatSession();
  } catch (err) {
    alert("Erro ao carregar amostras: " + err.message);
  }
}

// --- Utilitários ---
function readAtlasToken() {
  const url = new URL(window.location.href);
  const token = url.searchParams.get("token") || "";

  if (url.searchParams.has("token")) {
    url.searchParams.delete("token");
    history.replaceState(null, "", url.pathname + url.search + url.hash);
  }

  return token;
}

function apiFetch(resource, options = {}) {
  const headers = new Headers(options.headers);
  if (atlasToken) headers.set("X-Atlas-Token", atlasToken);
  return fetch(resource, { ...options, headers });
}

function formatMarkdown(text) {
  if (!text) return "";
  return escapeHtml(text)
    .replace(/^### (.*$)/gim, "<h3>$1</h3>")
    .replace(/^## (.*$)/gim, "<h2>$1</h2>")
    .replace(/^# (.*$)/gim, "<h1>$1</h1>")
    .replace(/\*\*(.*?)\*\*/gim, "<strong>$1</strong>")
    .replace(/\*(.*?)\*/gim, "<em>$1</em>")
    .replace(/^> (.*$)/gim, "<blockquote>$1</blockquote>")
    .replace(/^- (.*$)/gim, "<li>$1</li>")
    .replace(/\n\n/gim, "<p></p>")
    .replace(/\n/gim, "<br>");
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}
