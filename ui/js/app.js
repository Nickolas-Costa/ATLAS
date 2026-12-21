/* ==========================================================================
   ATLAS — UI (task hub, local-first)
   Endpoints e IDs preservados do backend Python (ver docs/ARCHITECTURE.md).
   ========================================================================== */

let currentSessionId = null;
let searchDebounceTimer = null;
let catalogCount = -1;
const atlasToken = readAtlasToken();

document.addEventListener("DOMContentLoaded", () => {
  // Cada init é isolado: se um falhar, os demais botões continuam funcionando.
  const bootSteps = [
    ["tabs", initTabs],
    ["theme", initTheme],
    ["sidebar", initSidebar],
    ["sessions", initChatSessions],
    ["search", initInstantSearch],
    ["listeners", initEventListeners],
    ["inspector", initInspectorDrawer],
    ["decision", initDecisionPanel],
    ["upload", initUploadFlow],
    ["glossary", initGlossaryCrud],
    ["occupations", initOccupations],
    ["matricula", initMatricula],
    ["settings-ia", initSettingsIa],
    ["settings-updates", initSettingsUpdates],
    ["llm-modal", initLlmModal],
    ["converter", initDocumentConverter],
  ];
  bootSteps.forEach(([name, fn]) => {
    try {
      fn();
    } catch (err) {
      console.error(`[Atlas] init '${name}' falhou sem interromper os demais:`, err);
    }
  });
  loadMeta();
  loadCatalog();
  loadGlossary();
  loadOccupations();
});

// --- Toasts e confirmação (sem alert/confirm nativos) ---
function toast(message, type = "") {
  const stack = document.getElementById("toast-container");
  if (!stack) return;
  const el = document.createElement("div");
  el.className = ("toast " + type).trim();
  el.textContent = message;
  stack.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

function confirmDialog(message, okLabel = "Confirmar") {
  return new Promise((resolve) => {
    const overlay = document.getElementById("confirm-modal");
    const text = document.getElementById("confirm-text");
    const ok = document.getElementById("confirm-ok");
    const cancel = document.getElementById("confirm-cancel");
    text.textContent = message;
    ok.textContent = okLabel;
    overlay.classList.remove("hidden");
    const done = (value) => {
      overlay.classList.add("hidden");
      ok.removeEventListener("click", onOk);
      cancel.removeEventListener("click", onCancel);
      resolve(value);
    };
    const onOk = () => done(true);
    const onCancel = () => done(false);
    ok.addEventListener("click", onOk);
    cancel.addEventListener("click", onCancel);
  });
}

// --- Abas (genérico por data-tab) ---
function initTabs() {
  const tabs = document.querySelectorAll(".nav-tab[data-tab]");
  const panes = document.querySelectorAll(".view-pane");

  tabs.forEach(tab => {
    tab.addEventListener("click", () => {
      const target = tab.getAttribute("data-tab");

      tabs.forEach(t => {
        t.classList.remove("active");
        t.removeAttribute("aria-current");
      });
      panes.forEach(p => p.classList.remove("active"));

      tab.classList.add("active");
      tab.setAttribute("aria-current", "page");
      const activePane = document.getElementById(target);
      if (activePane) {
        activePane.classList.add("active");
        if (target === "home-view") activePane.scrollTop = 0;
      }
      const layout = document.querySelector(".app-layout");
      if (layout) layout.dataset.currentView = target;

      if (target === "docs-view") loadCatalog();
      if (target === "audit-view") loadAudit();
      if (target === "mapa-view") loadMapaModule();
      if (target === "matricula-view") document.getElementById("mat-input").focus();
    });
  });

  document.querySelectorAll("[data-tab-target]").forEach(button => {
    button.addEventListener("click", () => {
      const target = button.getAttribute("data-tab-target");
      const tab = Array.from(tabs).find(item => item.getAttribute("data-tab") === target);
      if (tab) tab.click();
    });
  });
}

// --- Mapa: módulo carregado sob demanda (fora do boot) ---
let mapaModulePromise = null;
let mapaSkeletonHtml = null;

function injectMapaAsset(el) {
  return new Promise((resolve, reject) => {
    el.dataset.mapaAsset = "";
    el.addEventListener("load", resolve);
    el.addEventListener("error", () => {
      el.remove();
      reject(new Error("Falha ao carregar " + (el.src || el.href)));
    });
    document.head.appendChild(el);
  });
}

function loadMapaModule() {
  const root = document.getElementById("mapa-root");
  if (!root) return Promise.resolve();
  if (mapaModulePromise) return mapaModulePromise;
  if (mapaSkeletonHtml === null) mapaSkeletonHtml = root.innerHTML;
  root.innerHTML = mapaSkeletonHtml;
  root.setAttribute("aria-busy", "true");

  const assets = [];
  if (!document.querySelector("link[data-mapa-asset]")) {
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = "css/mapa.css";
    assets.push(injectMapaAsset(link));
  }
  if (!window.AtlasMapa) {
    const script = document.createElement("script");
    script.src = "js/mapa.js";
    assets.push(injectMapaAsset(script));
  }

  mapaModulePromise = Promise.all(assets)
    .then(() => window.AtlasMapa.mount(root, { apiFetch, toast, confirmDialog, atlasToken }))
    .then(() => root.removeAttribute("aria-busy"))
    .catch(err => {
      console.error("[Atlas] Mapa não carregou:", err);
      mapaModulePromise = null;
      root.removeAttribute("aria-busy");
      const box = document.createElement("div");
      box.className = "mapa-load-error";
      box.setAttribute("role", "alert");
      const msg = document.createElement("span");
      msg.textContent = "Não foi possível carregar o Mapa.";
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "btn btn-secondary btn-sm";
      retry.textContent = "Tentar novamente";
      retry.addEventListener("click", loadMapaModule);
      box.append(msg, retry);
      root.replaceChildren(box);
      if (document.getElementById("mapa-view").classList.contains("active")) retry.focus();
    });
  return mapaModulePromise;
}

// --- Tema (dark-first, persistido) ---
function setTheme(theme) {
  const light = theme === "light";
  document.body.classList.toggle("theme-light", light);
  document.body.classList.toggle("theme-dark", !light);
  try { localStorage.setItem("atlas-theme", theme); } catch (e) { /* ignore */ }

  const moon = document.getElementById("theme-icon-moon");
  const sun = document.getElementById("theme-icon-sun");
  const matriculaMoon = document.getElementById("matricula-theme-icon-moon");
  const matriculaSun = document.getElementById("matricula-theme-icon-sun");
  if (moon) moon.classList.toggle("hidden", light);
  if (sun) sun.classList.toggle("hidden", !light);
  if (matriculaMoon) matriculaMoon.classList.toggle("hidden", light);
  if (matriculaSun) matriculaSun.classList.toggle("hidden", !light);
  const toggle = document.getElementById("btn-toggle-theme");
  const matriculaToggle = document.getElementById("btn-matricula-toggle-theme");
  [toggle, matriculaToggle].forEach(button => {
    if (!button) return;
    button.setAttribute("aria-pressed", light ? "true" : "false");
    button.title = light ? "Usar tema escuro" : "Usar tema claro";
  });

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
  const matriculaToggle = document.getElementById("btn-matricula-toggle-theme");
  [toggle, matriculaToggle].forEach(button => {
    if (button) {
      button.addEventListener("click", () => {
        setTheme(document.body.classList.contains("theme-dark") ? "light" : "dark");
      });
    }
  });
  const toDark = document.getElementById("btn-theme-dark");
  const toLight = document.getElementById("btn-theme-light");
  if (toDark) toDark.addEventListener("click", () => setTheme("dark"));
  if (toLight) toLight.addEventListener("click", () => setTheme("light"));
}

// --- Versão e capacidades (fonte única: VERSION via /api/meta) ---
let isLlmAvailable = false;

function showLlmMissingModal() {
  const modal = document.getElementById("llm-modal");
  if (modal) modal.classList.remove("hidden");
}

function hideLlmMissingModal() {
  const modal = document.getElementById("llm-modal");
  if (modal) modal.classList.add("hidden");
}

function initLlmModal() {
  const modal = document.getElementById("llm-modal");
  const closeBtn = document.getElementById("btn-modal-llm-close");
  const openPageBtn = document.getElementById("btn-modal-open-models-page");
  const openFolderBtn = document.getElementById("btn-modal-open-models-folder");

  if (closeBtn && modal) {
    closeBtn.addEventListener("click", hideLlmMissingModal);
  }
  if (openPageBtn) {
    openPageBtn.addEventListener("click", async () => {
      try {
        await apiFetch("/api/open-models-page", { method: "POST" });
      } catch (err) {
        toast("Erro ao abrir página de modelos: " + err.message, "toast-error");
      }
    });
  }
  if (openFolderBtn) {
    openFolderBtn.addEventListener("click", async () => {
      try {
        await apiFetch("/api/open-models-folder", { method: "POST" });
      } catch (err) {
        toast("Erro ao abrir pasta de modelos: " + err.message, "toast-error");
      }
    });
  }
}

function updateLlmStatus(available, enabled) {
  isLlmAvailable = available;
  const toggle = document.getElementById("toggle-deep-reasoning");
  if (toggle) {
    toggle.disabled = false;
    toggle.checked = available && enabled;
    toggle.title = available
      ? "Quando ativo, tenta raciocínio com o modelo GGUF local."
      : "Clique para ver opções de modelos de IA local.";
  }
}

async function loadMeta() {
  try {
    const res = await apiFetch("/api/meta");
    const data = await res.json();
    const label = "v" + (data.version || "…");
    const pill = document.getElementById("app-version");
    if (pill) pill.textContent = label;

    isLlmAvailable = data.llm_available === true;
    const toggle = document.getElementById("toggle-deep-reasoning");
    const optDefault = document.getElementById("opt-llm-default");

    if (!isLlmAvailable) {
      if (toggle) toggle.checked = false;
      if (optDefault) optDefault.checked = false;
    }

    updateLlmStatus(isLlmAvailable, toggle ? toggle.checked : false);

    const modelName = document.getElementById("llm-model-name");
    if (modelName) {
      if (data.llm_available) {
        modelName.textContent = data.llm_model ? `${data.llm_model} (Ativo)` : "Modelo instalado (Ativo)";
      } else if (data.llm_model) {
        modelName.textContent = `${data.llm_model} (Requer llama-cpp-python)`;
      } else {
        modelName.textContent = "Nenhum modelo instalado";
      }
    }
    const modelsPath = document.getElementById("models-dir-path");
    if (modelsPath) modelsPath.textContent = "Abrir pasta de modelos";
    const llmState = document.getElementById("llm-state");
    if (llmState) {
      llmState.textContent = data.llm_available
        ? "Detectado — inferência local ativa"
        : (data.llm_model ? "GGUF encontrado (dependência pendente)" : "Ausente — respostas extrativas");
    }
  } catch (err) {
    isLlmAvailable = false;
    updateLlmStatus(false, false);
  }
}

// --- Quadro de decisão: só aparece após consulta; minimizável ---
function showDecisionPanel() {
  const panel = document.getElementById("decision-panel");
  if (!panel) return;
  panel.classList.remove("hidden");
  let minimized = false;
  try { minimized = localStorage.getItem("atlas-decision") === "min"; } catch (e) { /* ignore */ }
  panel.classList.toggle("minimized", minimized);
  syncDecisionToggle();
}

function hideDecisionPanel() {
  const panel = document.getElementById("decision-panel");
  if (!panel) return;
  panel.classList.add("hidden");
  document.getElementById("final-decision-text").value = "";
}

function syncDecisionToggle() {
  const panel = document.getElementById("decision-panel");
  const btn = document.getElementById("btn-toggle-decision");
  if (!panel || !btn) return;
  const min = panel.classList.contains("minimized");
  btn.setAttribute("aria-expanded", min ? "false" : "true");
  btn.title = min ? "Expandir quadro" : "Ocultar quadro";
}

function initDecisionPanel() {
  const btn = document.getElementById("btn-toggle-decision");
  if (!btn) return;
  btn.addEventListener("click", () => {
    const panel = document.getElementById("decision-panel");
    const min = panel.classList.toggle("minimized");
    try { localStorage.setItem("atlas-decision", min ? "min" : "open"); } catch (e) { /* ignore */ }
    syncDecisionToggle();
  });
}

// --- Inspetor como gaveta ---
function setInspector(open) {
  const layout = document.querySelector(".split-layout");
  const col = document.getElementById("inspector-column");
  const showBtn = document.getElementById("btn-show-inspector");
  const toggle = document.getElementById("btn-toggle-inspector");
  if (!layout || !col) return;
  layout.classList.toggle("inspector-hidden", !open);
  if (showBtn) showBtn.classList.toggle("hidden", open);
  if (toggle) {
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    toggle.title = open ? "Ocultar inspetor (mais espaço para o chat)" : "Mostrar inspetor";
  }
  try { localStorage.setItem("atlas-inspector", open ? "open" : "closed"); } catch (e) { /* ignore */ }
}

function initInspectorDrawer() {
  let open = true;
  try { open = localStorage.getItem("atlas-inspector") !== "closed"; } catch (e) { /* ignore */ }
  setInspector(open);
  const toggle = document.getElementById("btn-toggle-inspector");
  const showBtn = document.getElementById("btn-show-inspector");
  if (toggle) toggle.addEventListener("click", () => setInspector(false));
  if (showBtn) showBtn.addEventListener("click", () => setInspector(true));
}

// --- Listeners centrais ---
function initEventListeners() {
  const btnSend = document.getElementById("btn-send");
  const userInput = document.getElementById("user-input");

  btnSend.addEventListener("click", () => handleSendQuery());
  // Caixa de pergunta cresce com o texto até o max-height do CSS.
  userInput.addEventListener("input", () => {
    userInput.style.height = "auto";
    userInput.style.height = userInput.scrollHeight + "px";
  });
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
  const btnPruneEmpty = document.getElementById("btn-prune-empty-chats");
  if (btnPruneEmpty) btnPruneEmpty.addEventListener("click", pruneEmptySessions);
  const btnDeleteAll = document.getElementById("btn-delete-all-chats");
  if (btnDeleteAll) btnDeleteAll.addEventListener("click", deleteAllSessions);
  const btnViewPdf = document.getElementById("btn-view-pdf");
  const btnViewText = document.getElementById("btn-view-text");
  if (btnViewPdf && btnViewText) {
    btnViewPdf.addEventListener("click", () => switchViewerMode("pdf"));
    btnViewText.addEventListener("click", () => switchViewerMode("text"));
  }
  document.getElementById("btn-load-samples").addEventListener("click", handleLoadSamples);
  const btnPurgeSamples = document.getElementById("btn-purge-samples");
  if (btnPurgeSamples) btnPurgeSamples.addEventListener("click", handlePurgeSamples);
  document.getElementById("btn-submit-upload").addEventListener("click", handleUploadCategory);
  document.getElementById("btn-copy-decision").addEventListener("click", copyFinalDecision);
  const viewerBack = document.getElementById("btn-viewer-back");
  if (viewerBack) viewerBack.addEventListener("click", closeDocViewer);
  const auditReload = document.getElementById("btn-reload-audit");
  if (auditReload) auditReload.addEventListener("click", loadAudit);
  const modelsBtn = document.getElementById("btn-open-models");
  if (modelsBtn) {
    modelsBtn.addEventListener("click", async () => {
      try {
        await apiFetch("/api/open-models-page", { method: "POST" });
        toast("Hugging Face aberto no navegador.", "toast-success");
      } catch (err) {
        toast("Erro ao abrir: " + err.message, "toast-error");
      }
    });
  }
  const folderBtn = document.getElementById("btn-open-models-folder");
  if (folderBtn) {
    folderBtn.addEventListener("click", async () => {
      try {
        const res = await apiFetch("/api/open-models-folder", { method: "POST" });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Falha ao abrir a pasta");
      } catch (err) {
        toast("Erro ao abrir a pasta: " + err.message, "toast-error");
      }
    });
  }
  const llmToggle = document.getElementById("toggle-deep-reasoning");
  if (llmToggle) {
    llmToggle.addEventListener("change", () => {
      updateLlmStatus(!llmToggle.disabled, llmToggle.checked);
    });
  }
  document.querySelectorAll(".suggestion-tag[data-suggestion]").forEach(button => {
    button.addEventListener("click", () => useSuggestion(button.dataset.suggestion));
  });
}

// --- Navegação (ir para a aba antes de agir) ---
function goToTab(viewId) {
  const tab = document.querySelector(`.nav-tab[data-tab="${viewId}"]`);
  if (tab) tab.click();
  else {
    document.querySelectorAll(".nav-tab[data-tab]").forEach(t => {
      t.classList.remove("active");
      t.removeAttribute("aria-current");
    });
    document.querySelectorAll(".view-pane").forEach(p => p.classList.remove("active"));
    const pane = document.getElementById(viewId);
    if (pane) pane.classList.add("active");
    const layout = document.querySelector(".app-layout");
    if (layout) layout.dataset.currentView = viewId;
  }
}

// --- Sidebar colapsável (trilho mantém acesso) ---
function initSidebar() {
  const layout = document.querySelector(".app-layout");
  const btn = document.getElementById("btn-toggle-sidebar");
  if (!layout || !btn) return;
  let collapsed = false;
  try { collapsed = localStorage.getItem("atlas-sidebar") === "collapsed"; } catch (e) { /* ignore */ }
  const apply = (value) => {
    layout.classList.toggle("sidebar-collapsed", value);
    btn.setAttribute("aria-expanded", value ? "false" : "true");
    btn.title = value ? "Expandir barra lateral" : "Recolher barra lateral";
    btn.setAttribute("aria-label", value ? "Expandir barra lateral" : "Recolher barra lateral");
    try { localStorage.setItem("atlas-sidebar", value ? "collapsed" : "open"); } catch (e) { /* ignore */ }
  };
  apply(collapsed);
  btn.addEventListener("click", () => apply(!layout.classList.contains("sidebar-collapsed")));
}

// --- Sessões (Recentes; sessão só nasce na primeira pergunta) ---
function startLocalChat(navigate = true) {
  if (navigate) goToTab("search-view");
  currentSessionId = null;
  document.getElementById("messages-list").innerHTML =
    welcomeMessageHTML("Nova consulta iniciada. Busque acima ou pergunte abaixo — indico documento, versão e trecho de cada resposta.");
  hideDecisionPanel();
  document.getElementById("inspector-content").innerHTML = `
    <div class="empty-state">
      <h3>Nenhuma consulta ativa</h3>
      <p>Consulte para ver documento, versão, item e relevância de cada fonte.</p>
    </div>`;
  loadSessionsList();
}

async function initChatSessions() {
  await loadSessionsList();
  startLocalChat(false);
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
  startLocalChat();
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

    if (lastDec) {
      document.getElementById("final-decision-text").value = lastDec;
      showDecisionPanel();
    }
    if (lastCitations.length) renderInspectorCitations({ citations: lastCitations });
  } catch (err) {
    msgContainer.innerHTML = `<div class="text-danger">Erro ao carregar mensagens: ${escapeHtml(err.message)}</div>`;
  }
}

async function deleteSession(sessionId) {
  const title = "Excluir esta conversa?";
  if (!await confirmDialog(title, "Excluir")) return;
  try {
    await apiFetch("/api/delete-session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId })
    });
    if (currentSessionId === sessionId) {
      startLocalChat();
    } else {
      loadSessionsList();
    }
  } catch (err) {
    toast("Erro ao excluir conversa: " + err.message, "toast-error");
  }
}

async function pruneEmptySessions() {
  try {
    const res = await apiFetch("/api/prune-sessions", { method: "POST" });
    const data = await res.json();
    const count = data.removed || 0;
    toast(count > 0 ? `${count} conversa(s) vazia(s) removida(s).` : "Nenhuma conversa vazia encontrada.", count > 0 ? "toast-success" : "toast-info");
    await loadSessionsList();
  } catch (err) {
    toast("Erro ao excluir conversas vazias: " + err.message, "toast-error");
  }
}

async function deleteAllSessions() {
  const ok = await confirmDialog("Deseja apagar TODO o histórico de conversas?", "Apagar Tudo");
  if (!ok) return;
  try {
    const res = await apiFetch("/api/delete-all-sessions", { method: "POST" });
    const data = await res.json();
    toast(`${data.removed || 0} conversa(s) removida(s).`, "toast-success");
    startLocalChat();
    await loadSessionsList();
  } catch (err) {
    toast("Erro ao excluir todas as conversas: " + err.message, "toast-error");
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
  goToTab("search-view");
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
  goToTab("search-view");
  const input = document.getElementById("user-input");
  input.value = text;
  handleSendQuery();
}

// --- Consulta (sessão nasce aqui: consulta vazia nunca é salva) ---
async function ensureSession() {
  if (currentSessionId) return currentSessionId;
  const res = await apiFetch("/api/new-session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: "Nova consulta" })
  });
  const data = await res.json();
  currentSessionId = data.session_id;
  return currentSessionId;
}

async function handleSendQuery() {
  const input = document.getElementById("user-input");
  const filterSelect = document.getElementById("filter-doc-select");
  const incognito = document.getElementById("toggle-incognito").checked;
  const question = input.value.trim();

  if (!question) return;

  if (catalogCount === 0) {
    toast("Nenhum normativo anexado: abra Documentos → Anexar documento ou Carregar amostras. O app não traz normativos de fábrica.", "toast-error");
    goToTab("docs-view");
    return;
  }

  appendMessage("user", question);
  input.value = "";
  input.style.height = "";

  const loadingId = appendMessage("bot", "Consultando documentos e verificando parâmetros vigentes…");
  const deepReasoning = document.getElementById("toggle-deep-reasoning").checked;

  try {
    const sessionId = await ensureSession();
    const res = await apiFetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        session_id: sessionId,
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
      showDecisionPanel();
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
        <h3>Nenhum documento aplicável</h3>
        <p>A pergunta não encontrou correspondência nos documentos vigentes.</p>
      </div>`;
    return;
  }

  container.innerHTML = "";
  citations.forEach((c, idx) => {
    const card = document.createElement("div");
    card.className = "citation-card";

    const top = document.createElement("div");
    top.className = "citation-top";
    const num = document.createElement("span");
    num.className = "citation-num";
    num.textContent = String(idx + 1);
    const head = document.createElement("div");
    head.className = "citation-head";
    const name = document.createElement("span");
    name.textContent = c.friendly_name || c.doc_code;
    const score = document.createElement("span");
    score.className = "citation-score";
    score.textContent = (c.version_label || "");
    head.appendChild(name);
    head.appendChild(score);
    top.appendChild(num);
    top.appendChild(head);

    const rel = document.createElement("div");
    rel.className = "citation-rel";
    rel.title = "Relevância: " + ((c.score || 0) * 100).toFixed(0) + "%";
    const fill = document.createElement("div");
    fill.className = "citation-rel-fill";
    fill.style.width = Math.max(0, Math.min(100, (c.score || 0) * 100)) + "%";
    rel.appendChild(fill);

    const section = document.createElement("div");
    section.className = "citation-section";
    section.textContent = (c.section_title || "Geral") + " · pág. " + (c.page_number || 1);

    const snippet = document.createElement("div");
    snippet.className = "citation-snippet";
    snippet.textContent = c.snippet;

    const view = document.createElement("button");
    view.type = "button";
    view.className = "link-btn";
    view.textContent = "Ver trecho no documento";
    view.addEventListener("click", () => openDocViewer(c.doc_code, c.chunk_id));

    card.appendChild(top);
    card.appendChild(rel);
    card.appendChild(section);
    card.appendChild(snippet);
    card.appendChild(view);
    container.appendChild(card);
  });
}

// --- Visualizador de documento dentro do chat ---
let currentViewerDocCode = null;

function switchViewerMode(mode) {
  const pdfPane = document.getElementById("viewer-pdf-pane");
  const textPane = document.getElementById("viewer-body");
  const btnPdf = document.getElementById("btn-view-pdf");
  const btnText = document.getElementById("btn-view-text");
  if (!pdfPane || !textPane) return;
  if (mode === "pdf") {
    pdfPane.classList.remove("hidden");
    textPane.classList.add("hidden");
    if (btnPdf) btnPdf.classList.add("active");
    if (btnText) btnText.classList.remove("active");
  } else {
    pdfPane.classList.add("hidden");
    textPane.classList.remove("hidden");
    if (btnText) btnText.classList.add("active");
    if (btnPdf) btnPdf.classList.remove("active");
  }
}

function getDocumentFileUrl(docCode, pageNumber) {
  let url = `/api/document-file?doc_code=${encodeURIComponent(docCode || "")}`;
  if (atlasToken) {
    url += `&token=${encodeURIComponent(atlasToken)}`;
  }
  if (pageNumber) {
    url += `#page=${pageNumber}`;
  }
  return url;
}

async function openDocViewer(docCode, targetChunkId) {
  const viewer = document.getElementById("doc-viewer");
  const column = viewer.closest(".chat-column");
  const body = document.getElementById("viewer-body");
  const iframe = document.getElementById("viewer-pdf-frame");
  currentViewerDocCode = docCode;
  body.innerHTML = `<div class="empty-state"><p>Carregando documento…</p></div>`;
  viewer.classList.remove("hidden");
  column.classList.add("viewing-doc");

  try {
    const res = await apiFetch(`/api/document?doc_code=${encodeURIComponent(docCode || "")}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Falha ao carregar");
    const doc = data.document;
    const isPdf = (doc.file_type || "").toLowerCase() === ".pdf";
    // Só PDF tem visualização fiel; demais formatos mostram os trechos extraídos.
    document.getElementById("btn-view-pdf").classList.toggle("hidden", !isPdf);
    document.getElementById("viewer-title").textContent = `${doc.friendly_name} [${doc.code}]`;
    document.getElementById("viewer-meta").textContent =
      `${doc.version_label} · vigência ${doc.effective_date || "não informada"} · ${doc.total_chunks} trechos`;

    let targetPage = 1;
    body.innerHTML = "";
    (data.chunks || []).forEach((ch) => {
      const div = document.createElement("div");
      const isTarget = targetChunkId && ch.chunk_id === targetChunkId;
      if (isTarget) {
        div.id = "viewer-target-chunk";
        targetPage = ch.page_number || 1;
      }
      div.className = "doc-chunk" + (isTarget ? " doc-chunk-target" : "");
      const head = document.createElement("div");
      head.className = "doc-chunk-head";
      const left = document.createElement("span");
      left.textContent = (ch.section_title || "Geral") + " · pág. " + (ch.page_number || 1);
      head.appendChild(left);
      const p = document.createElement("p");
      p.textContent = ch.content || "";
      div.appendChild(head);
      div.appendChild(p);

      if (isPdf) {
        div.addEventListener("click", () => {
          if (iframe) iframe.src = getDocumentFileUrl(docCode, ch.page_number || 1);
          switchViewerMode("pdf");
        });
      }

      body.appendChild(div);
    });

    if (iframe) {
      iframe.src = isPdf ? getDocumentFileUrl(docCode, targetPage) : "about:blank";
    }

    if (isPdf) {
      switchViewerMode("pdf");
    } else {
      switchViewerMode("text");
    }

    const target = document.getElementById("viewer-target-chunk");
    if (target) target.scrollIntoView({ block: "center" });
  } catch (err) {
    body.innerHTML = `<div class="empty-state"><p>Erro: ${escapeHtml(err.message)}</p></div>`;
  }
}

function closeDocViewer() {
  const viewer = document.getElementById("doc-viewer");
  viewer.classList.add("hidden");
  viewer.closest(".chat-column").classList.remove("viewing-doc");
}

function copyFinalDecision() {
  const textarea = document.getElementById("final-decision-text");
  const btn = document.getElementById("btn-copy-decision");
  const text = textarea.value.trim();
  if (!text) {
    toast("Nenhuma decisão no quadro para copiar.", "toast-error");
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

// --- Upload por categoria (arquivo real ou texto colado) ---
let pendingUploadFile = null;
let catalogDocs = [];
const MAX_UPLOAD_MB = 30; // espelha config.MAX_UPLOAD_BYTES

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] || "");
    reader.onerror = () => reject(new Error("Falha ao ler o arquivo"));
    reader.readAsDataURL(file);
  });
}

function prefillUploadFromFilename(filename) {
  const base = filename.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim();
  const friendly = document.getElementById("up-friendly-name");
  const code = document.getElementById("up-code");
  if (friendly && !friendly.value) friendly.value = base;
  if (code && !code.value) code.value = base.toUpperCase().replace(/ /g, "_");
  const label = document.getElementById("upload-dropzone-label");
  const zone = document.getElementById("upload-dropzone");
  if (label) label.textContent = "Arquivo: " + filename;
  if (zone) zone.classList.add("has-file");
}

function initUploadFlow() {
  const showBtn = document.getElementById("btn-show-upload");
  const panel = document.getElementById("upload-panel");
  if (showBtn && panel) {
    showBtn.addEventListener("click", () => {
      panel.classList.toggle("hidden");
      showBtn.textContent = panel.classList.contains("hidden") ? "Anexar documento" : "Fechar anexo";
    });
  }
  const input = document.getElementById("up-file-input");
  const zone = document.getElementById("upload-dropzone");
  if (zone && input) {
    zone.addEventListener("click", () => input.click());
    zone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); }
    });
    input.addEventListener("change", () => {
      if (input.files && input.files[0]) {
        pendingUploadFile = input.files[0];
        prefillUploadFromFilename(pendingUploadFile.name);
        toggleUploadFieldsForFile(pendingUploadFile.name);
      }
    });
  }
  initGlobalDropzone();
}

function openDocsUploadWithFile(file) {
  document.querySelector('.nav-tab[data-tab="docs-view"]').click();
  const panel = document.getElementById("upload-panel");
  const showBtn = document.getElementById("btn-show-upload");
  if (panel && panel.classList.contains("hidden") && showBtn) showBtn.click();
  pendingUploadFile = file;
  prefillUploadFromFilename(file.name);
  toggleUploadFieldsForFile(file.name);
  document.getElementById("up-friendly-name").focus();
  toast("Arquivo pronto para anexar: " + file.name, "toast-success");
}

// Arquivo anexado: esconde o texto integral, mostra observações + palavras-chave.
function toggleUploadFieldsForFile(filename) {
  const hasFile = Boolean(filename);
  const contentGroup = document.getElementById("up-content-group");
  const notesGroup = document.getElementById("up-notes-group");
  if (contentGroup) contentGroup.classList.toggle("hidden", hasFile);
  if (notesGroup) notesGroup.classList.toggle("hidden", !hasFile);
}

function initGlobalDropzone() {
  const overlay = document.getElementById("drop-overlay");
  if (!overlay) return;
  let depth = 0;
  document.addEventListener("dragenter", (e) => {
    if (!e.dataTransfer || ![...e.dataTransfer.types].includes("Files")) return;
    e.preventDefault();
    depth += 1;
    overlay.classList.remove("hidden");
    overlay.setAttribute("aria-hidden", "false");
  });
  document.addEventListener("dragover", (e) => {
    if (!overlay.classList.contains("hidden")) e.preventDefault();
  });
  document.addEventListener("dragleave", (e) => {
    if (overlay.classList.contains("hidden")) return;
    e.preventDefault();
    depth = Math.max(0, depth - 1);
    if (depth === 0) {
      overlay.classList.add("hidden");
      overlay.setAttribute("aria-hidden", "true");
    }
  });
  document.addEventListener("drop", (e) => {
    if (overlay.classList.contains("hidden")) return;
    e.preventDefault();
    depth = 0;
    overlay.classList.add("hidden");
    overlay.setAttribute("aria-hidden", "true");
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) openDocsUploadWithFile(file);
  });
}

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

  if (!friendlyName || (!content && !pendingUploadFile)) {
    toast("Informe a categoria e anexe o arquivo ou cole o conteúdo.", "toast-error");
    return;
  }

  // Mesma regra do servidor: categoria (ou código) igual substitui a versão vigente.
  const effectiveCode = (code || friendlyName.toUpperCase().replace(/ /g, "_")).toUpperCase();
  const replaced = catalogDocs.find(d => (d.friendly_name || "").toUpperCase() === friendlyName.toUpperCase())
    || catalogDocs.find(d => (d.code || "").toUpperCase() === effectiveCode);
  if (replaced && !await confirmDialog(
    `"${replaced.friendly_name}" [${replaced.code}] ${replaced.version_label} já está na biblioteca. O novo arquivo vai substituir essa versão. Continuar?`,
    "Substituir")) return;

  progressBox.classList.remove("hidden");
  statusBox.classList.add("hidden");
  progressFill.classList.remove("indeterminate");
  progressFill.style.width = "5%";

  const startedAt = Date.now();
  progressText.textContent = "5% — Iniciando processamento… (0s)";

  try {
    const payload = {
      friendly_name: friendlyName,
      code: code || friendlyName.toUpperCase().replace(/ /g, "_"),
      version_label: versionLabel || "v1 · Vigente",
      effective_date: effDate,
      async: true
    };
    if (pendingUploadFile) {
      if (pendingUploadFile.size > MAX_UPLOAD_MB * 1024 * 1024) {
        throw new Error(`Arquivo com ${(pendingUploadFile.size / 1048576).toFixed(1)} MB: o limite é ${MAX_UPLOAD_MB} MB. Divida o pacote ZIP em partes menores.`);
      }
      payload.filename = pendingUploadFile.name;
      payload.content_b64 = await fileToBase64(pendingUploadFile);
      const notesEl = document.getElementById("up-notes");
      const kwEl = document.getElementById("up-keywords");
      if (notesEl && notesEl.value.trim()) payload.notes = notesEl.value.trim();
      if (kwEl && kwEl.value.trim()) payload.keywords = kwEl.value.trim();
    } else {
      payload.content = content;
    }

    const res = await apiFetch("/api/upload-category", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    const initData = await res.json();
    if (!res.ok) throw new Error(initData.error || "Falha na solicitação");

    const jobId = initData.job_id;
    if (!jobId) throw new Error("ID de job não retornado pelo servidor");

    const cancelBtn = document.getElementById("btn-cancel-upload");
    if (cancelBtn) {
      cancelBtn.classList.remove("hidden");
      cancelBtn.onclick = async () => {
        try {
          await apiFetch("/api/cancel-upload", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ job_id: jobId })
          });
          toast("Cancelamento solicitado...", "toast-info");
        } catch (e) {
          console.error("Erro ao cancelar job:", e);
        }
      };
    }

    // Polling do progresso real
    // Uma consulta por vez: com o servidor ocupado, requisições não se acumulam.
    let pollBusy = false;
    await new Promise((resolve, reject) => {
      const pollTimer = setInterval(async () => {
        if (pollBusy) return;
        pollBusy = true;
        try {
          const pollRes = await apiFetch(`/api/upload-progress?job_id=${encodeURIComponent(jobId)}`);
          const job = await pollRes.json();
          if (!pollRes.ok) {
            clearInterval(pollTimer);
            if (cancelBtn) cancelBtn.classList.add("hidden");
            return reject(new Error(job.error || "Falha ao consultar progresso"));
          }

          const elapsed = Math.floor((Date.now() - startedAt) / 1000);
          const pct = Math.max(5, Math.min(100, job.percent || 5));
          const msg = job.message || "Processando...";
          progressFill.style.width = pct + "%";
          progressText.textContent = `${pct}% — ${msg} (${elapsed}s)`;

          if (job.status === "completed") {
            clearInterval(pollTimer);
            if (cancelBtn) cancelBtn.classList.add("hidden");
            const data = job.result || {};
            let msgText = `${data.message || 'Indexado com sucesso!'} (${data.total_chunks || 0} trechos indexados).`;
            if (data.purged) {
              msgText += ` Versão anterior (${data.purged.old_version_label}) removida.`;
            }
            statusBox.className = "status-result";
            statusBox.textContent = msgText;
            statusBox.classList.remove("hidden");
            pendingUploadFile = null;
            ["up-friendly-name", "up-code", "up-version-label", "up-effective-date", "up-content", "up-notes", "up-keywords"]
              .forEach(id => { const el = document.getElementById(id); if (el) el.value = ""; });
            const fileInput = document.getElementById("up-file-input");
            if (fileInput) fileInput.value = "";
            const zone = document.getElementById("upload-dropzone");
            if (zone) zone.classList.remove("has-file");
            const zoneLabel = document.getElementById("upload-dropzone-label");
            if (zoneLabel) zoneLabel.textContent = "Clique para escolher (.doc, .docx, .docm, .dot, .dotx, .dotm, .odt, .rtf, .pdf, .txt, .xlsx, .zip…) ou arraste o arquivo";
            loadCatalog();
            resolve();
          } else if (job.status === "failed" || job.status === "cancelled") {
            clearInterval(pollTimer);
            if (cancelBtn) cancelBtn.classList.add("hidden");
            reject(new Error(job.error || "Processamento cancelado pelo usuário"));
          }
        } catch (err) {
          clearInterval(pollTimer);
          if (cancelBtn) cancelBtn.classList.add("hidden");
          reject(err);
        } finally {
          pollBusy = false;
        }
      }, 400);
    });

  } catch (err) {
    progressFill.style.width = "100%";
    progressText.textContent = "Erro na ingestão";
    statusBox.className = "status-result text-danger";
    statusBox.textContent = "Erro: " + err.message;
    statusBox.classList.remove("hidden");
  }
}

// --- Auditoria (somente leitura) ---
async function loadAudit() {
  const tbody = document.getElementById("audit-table-body");
  if (!tbody) return;
  try {
    const res = await apiFetch("/api/audit?limit=100");
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Falha ao carregar");
    const logs = data.logs || [];
    if (!logs.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="text-center">Nenhuma consulta registrada.</td></tr>`;
      return;
    }
    tbody.innerHTML = "";
    logs.forEach(l => {
      const tr = document.createElement("tr");
      const date = document.createElement("td");
      try {
        date.textContent = new Date(l.timestamp).toLocaleString([], {
          day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"
        });
      } catch (e) { date.textContent = l.timestamp || ""; }
      const q = document.createElement("td");
      q.textContent = l.query || "";
      const conf = document.createElement("td");
      conf.textContent = l.confidence != null ? Math.round(l.confidence * 100) + "%" : "—";
      const grounded = document.createElement("td");
      grounded.textContent = l.is_grounded ? "Sim" : "Não";
      const time = document.createElement("td");
      time.textContent = l.processing_time_ms != null ? Math.round(l.processing_time_ms) + "ms" : "—";
      tr.append(date, q, conf, grounded, time);
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" class="text-center text-danger">Erro: ${escapeHtml(err.message)}</td></tr>`;
  }
}

// --- Biblioteca (Documentos) ---
async function loadCatalog() {
  const tbody = document.getElementById("catalog-table-body");
  const filterSelect = document.getElementById("filter-doc-select");

  try {
    const res = await apiFetch("/api/catalog?all=false");
    const data = await res.json();
    const docs = data.catalog || [];
    catalogDocs = docs;
    catalogCount = docs.length;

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

    const convDocSelect = document.getElementById("conv-doc-select");
    if (convDocSelect) {
      convDocSelect.innerHTML = `<option value="">Cole o texto abaixo ou escolha um documento...</option>`;
      docs.forEach(d => {
        const opt = document.createElement("option");
        opt.value = d.code;
        opt.textContent = `${d.friendly_name} [${d.code}]`;
        convDocSelect.appendChild(opt);
      });
    }

    if (!docs.length) {
      tbody.innerHTML = `<tr><td colspan="8" class="text-center">Nenhum documento. Use “Carregar amostras”.</td></tr>`;
      return;
    }

    tbody.innerHTML = "";
    docs.forEach(d => {
      const tr = document.createElement("tr");
      const cells = [
        d.friendly_name, d.code, d.title,
        d.version_label, d.effective_date || "—",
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
      const actions = document.createElement("td");
      const viewBtn = document.createElement("button");
      viewBtn.type = "button";
      viewBtn.className = "link-btn";
      viewBtn.textContent = "Ver";
      viewBtn.title = "Visualizar documento";
      viewBtn.addEventListener("click", () => { goToTab("search-view"); openDocViewer(d.code, null); });
      const replaceBtn = document.createElement("button");
      replaceBtn.type = "button";
      replaceBtn.className = "link-btn";
      replaceBtn.textContent = "Substituir";
      replaceBtn.title = "Anexar nova versão desta categoria";
      replaceBtn.addEventListener("click", () => replaceDocument(d.friendly_name, d.code));
      const convertBtn = document.createElement("button");
      convertBtn.type = "button";
      convertBtn.className = "link-btn";
      convertBtn.textContent = "Converter";
      convertBtn.title = "Salvar / converter este documento para outro formato";
      convertBtn.addEventListener("click", () => promptConvertDocument(d.code, d.friendly_name));
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "link-btn link-btn-danger";
      delBtn.textContent = "Excluir";
      delBtn.title = "Excluir documento e trechos";
      delBtn.addEventListener("click", () => deleteDocument(d.doc_id, d.friendly_name));
      actions.appendChild(viewBtn);
      actions.appendChild(replaceBtn);
      actions.appendChild(convertBtn);
      actions.appendChild(delBtn);
      tr.appendChild(actions);
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="8" class="text-center text-danger">Erro: ${escapeHtml(err.message)}</td></tr>`;
  }
}

async function deleteDocument(docId, friendlyName) {
  if (!await confirmDialog(`Excluir "${friendlyName}" e todos os seus trechos?`, "Excluir")) return;
  try {
    const res = await apiFetch("/api/delete-document", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doc_id: docId })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Falha ao excluir");
    toast("Documento excluído.", "toast-success");
    loadCatalog();
  } catch (err) {
    toast("Erro ao excluir: " + err.message, "toast-error");
  }
}

function replaceDocument(friendlyName, code) {
  const panel = document.getElementById("upload-panel");
  const showBtn = document.getElementById("btn-show-upload");
  if (panel && panel.classList.contains("hidden") && showBtn) showBtn.click();
  document.getElementById("up-friendly-name").value = friendlyName || "";
  document.getElementById("up-code").value = code || "";
  document.getElementById("up-friendly-name").focus();
}

// --- Listas editáveis (POO: pai genérico, filhos herdam) ---
class EntityList {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
  }
  clear() { if (this.container) this.container.innerHTML = ""; }
  error(message) {
    if (!this.container) return;
    this.container.innerHTML = `<div class="empty-state"><p>${escapeHtml(message)}</p></div>`;
  }
  async post(path, body) {
    const res = await apiFetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Falha na operação");
    return data;
  }
}

class GlossaryList extends EntityList {
  constructor() {
    super("glossary-container");
  }
  render(glossary) {
    this.clear();
    Object.entries(glossary).forEach(([term, def]) => {
      const card = document.createElement("div");
      card.className = "glossary-card";
      card.dataset.term = term;
      const termEl = document.createElement("div");
      termEl.className = "glossary-term";
      termEl.textContent = term;
      const defEl = document.createElement("div");
      defEl.className = "glossary-def";
      defEl.textContent = def;
      const actions = document.createElement("div");
      actions.className = "glossary-card-actions";
      const edit = document.createElement("button");
      edit.type = "button";
      edit.className = "link-btn";
      edit.textContent = "Renomear / alterar";
      edit.addEventListener("click", () => this.startEdit(card, term, def));
      const del = document.createElement("button");
      del.type = "button";
      del.className = "link-btn link-btn-danger";
      del.textContent = "Excluir";
      del.addEventListener("click", () => this.remove(term));
      actions.appendChild(edit);
      actions.appendChild(del);
      card.appendChild(termEl);
      card.appendChild(defEl);
      card.appendChild(actions);
      this.container.appendChild(card);
    });
  }
  startEdit(card, term, def) {
    card.innerHTML = "";
    const wrap = document.createElement("div");
    wrap.className = "glossary-edit";
    const termInput = document.createElement("input");
    termInput.value = term;
    termInput.setAttribute("aria-label", "Sigla");
    termInput.maxLength = 40;
    const defInput = document.createElement("input");
    defInput.value = def;
    defInput.setAttribute("aria-label", "Definição");
    defInput.maxLength = 500;
    const actions = document.createElement("div");
    actions.className = "glossary-card-actions";
    const save = document.createElement("button");
    save.type = "button";
    save.className = "link-btn";
    save.textContent = "Salvar";
    save.addEventListener("click", () => this.save(term, termInput.value, defInput.value));
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "link-btn";
    cancel.textContent = "Cancelar";
    cancel.addEventListener("click", loadGlossary);
    actions.appendChild(save);
    actions.appendChild(cancel);
    wrap.appendChild(termInput);
    wrap.appendChild(defInput);
    wrap.appendChild(actions);
    card.appendChild(wrap);
    termInput.focus();
  }
  async save(term, newTerm, definition) {
    try {
      await this.post("/api/glossary/update", { term, new_term: newTerm, definition });
      toast("Sigla atualizada.", "toast-success");
      loadGlossary();
    } catch (err) {
      toast("Erro ao atualizar: " + err.message, "toast-error");
    }
  }
  async remove(term) {
    if (!await confirmDialog(`Excluir a sigla "${term}"?`, "Excluir")) return;
    try {
      await this.post("/api/glossary/delete", { term });
      toast("Sigla excluída.", "toast-success");
      loadGlossary();
    } catch (err) {
      toast("Erro ao excluir: " + err.message, "toast-error");
    }
  }
}

const glossaryList = new GlossaryList();

class OccupationsList extends EntityList {
  constructor() {
    super("occ-formal-list");
    this.formalBox = document.getElementById("occ-formal-list");
    this.informalBox = document.getElementById("occ-informal-list");
  }
  renderGrouped(items) {
    const formal = (items || []).filter(p => p.category === "formal");
    const informal = (items || []).filter(p => p.category !== "formal");
    document.getElementById("occ-count").textContent = `${items.length}`;
    document.getElementById("occ-formal-count").textContent = `${formal.length}`;
    document.getElementById("occ-informal-count").textContent = `${informal.length}`;
    this._renderInto(this.formalBox, formal);
    this._renderInto(this.informalBox, informal);
  }
  _renderInto(box, items) {
    if (!box) return;
    box.innerHTML = "";
    items.forEach((p) => box.appendChild(this.card(p)));
    if (!items.length) {
      box.innerHTML = `<div class="empty-state"><p>Nenhuma ocupação aqui.</p></div>`;
    }
  }
  card(p) {
    const card = document.createElement("div");
    card.className = "glossary-card";
    card.dataset.id = p.prof_id;
    const termEl = document.createElement("div");
    termEl.className = "glossary-term";
    termEl.textContent = p.name;
    const defEl = document.createElement("div");
    defEl.className = "glossary-def";
    defEl.textContent = (p.source === "user" ? "Sua · " : "")
      + (p.keywords ? p.keywords + (p.synonyms ? " · " : "") : "")
      + (p.synonyms ? "sinônimos: " + p.synonyms : "");
    if (!defEl.textContent) defEl.textContent = "—";
    const actions = document.createElement("div");
    actions.className = "glossary-card-actions";
    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "link-btn";
    edit.textContent = "Renomear / alterar";
    edit.addEventListener("click", () => this.startEdit(card, p));
    const del = document.createElement("button");
    del.type = "button";
    del.className = "link-btn link-btn-danger";
    del.textContent = "Excluir";
    del.addEventListener("click", () => this.remove(p.prof_id, p.name));
    actions.appendChild(edit);
    actions.appendChild(del);
    card.appendChild(termEl);
    card.appendChild(defEl);
    card.appendChild(actions);
    return card;
  }
  startEdit(card, p) {
    card.innerHTML = "";
    const wrap = document.createElement("div");
    wrap.className = "glossary-edit";
    const nameInput = document.createElement("input");
    nameInput.value = p.name;
    nameInput.setAttribute("aria-label", "Profissão");
    nameInput.maxLength = 120;
    const catSelect = document.createElement("select");
    catSelect.className = "select-filter";
    catSelect.setAttribute("aria-label", "Categoria");
    ["formal", "informal"].forEach((c) => {
      const opt = document.createElement("option");
      opt.value = c;
      opt.textContent = c === "formal" ? "Formal" : "Informal";
      if (c === p.category) opt.selected = true;
      catSelect.appendChild(opt);
    });
    const kwInput = document.createElement("input");
    kwInput.value = p.keywords || "";
    kwInput.setAttribute("aria-label", "Palavras-chave");
    kwInput.maxLength = 500;
    const synInput = document.createElement("input");
    synInput.value = p.synonyms || "";
    synInput.setAttribute("aria-label", "Sinônimos (separados por vírgula)");
    synInput.maxLength = 2000;
    const actions = document.createElement("div");
    actions.className = "glossary-card-actions";
    const save = document.createElement("button");
    save.type = "button";
    save.className = "link-btn";
    save.textContent = "Salvar";
    save.addEventListener("click", () => this.save(p.prof_id, {
      name: nameInput.value, category: catSelect.value,
      keywords: kwInput.value, synonyms: synInput.value
    }));
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "link-btn";
    cancel.textContent = "Cancelar";
    cancel.addEventListener("click", loadOccupations);
    actions.appendChild(save);
    actions.appendChild(cancel);
    wrap.append(nameInput, catSelect, kwInput, synInput, actions);
    card.appendChild(wrap);
    nameInput.focus();
  }
  async save(profId, body) {
    try {
      const data = await this.post("/api/professions/update", { prof_id: profId, ...body });
      if (!data) throw new Error("Falha ao atualizar");
      toast("Ocupação atualizada.", "toast-success");
      loadOccupations();
    } catch (err) {
      toast("Erro ao atualizar: " + err.message, "toast-error");
    }
  }
  async remove(profId, name) {
    if (!await confirmDialog(`Excluir "${name}" da lista?`, "Excluir")) return;
    try {
      await this.post("/api/professions/delete", { prof_id: profId });
      toast("Ocupação excluída.", "toast-success");
      loadOccupations();
    } catch (err) {
      toast("Erro ao excluir: " + err.message, "toast-error");
    }
  }
}

const occupationsList = new OccupationsList();

function bindCollapsible(btnId, bodyId) {
  const btn = document.getElementById(btnId);
  const body = document.getElementById(bodyId);
  if (!btn || !body) return;
  btn.addEventListener("click", () => {
    const open = body.classList.toggle("hidden");
    btn.setAttribute("aria-expanded", open ? "false" : "true");
  });
  btn.setAttribute("aria-expanded", "false");
}

async function postTool(path, body) {
  const res = await apiFetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "Falha na ferramenta");
  return data;
}

function initMatricula() {
  const input = document.getElementById("mat-input");
  const output = document.getElementById("mat-output");
  const cleanBtn = document.getElementById("btn-mat-clean");
  const orgBtn = document.getElementById("btn-mat-organize");
  const copyBtn = document.getElementById("btn-mat-copy");
  const clearBtn = document.getElementById("btn-mat-clear");
  const resultBox = document.getElementById("mat-result-box");
  const aiResultBox = document.getElementById("mat-ai-result-box");
  if (!input || !output || !cleanBtn || !orgBtn || !copyBtn || !resultBox || !aiResultBox) return;

  let processedSource = null;
  const setStatus = (element, message, state = "") => {
    element.textContent = message;
    element.classList.toggle("hidden", !message);
    element.dataset.state = state;
  };
  const setResult = (value, source, message) => {
    output.value = value;
    processedSource = source;
    copyBtn.disabled = !value;
    setStatus(resultBox, message);
  };
  const clearResult = () => {
    output.value = "";
    processedSource = null;
    copyBtn.disabled = true;
    setStatus(resultBox, "");
    setStatus(aiResultBox, "");
  };
  const formatCharacters = (characters) => {
    const shown = characters.slice(0, 6).map(char => {
      if (char.trim()) return `“${char}”`;
      return `U+${char.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")}`;
    });
    if (characters.length > shown.length) shown.push(`+${characters.length - shown.length}`);
    return shown.join(", ");
  };

  input.addEventListener("input", () => {
    if (processedSource !== null && input.value !== processedSource) {
      clearResult();
      setStatus(resultBox, "A entrada mudou. Normalize novamente antes de copiar.", "pending");
    }
  });
  output.addEventListener("input", () => {
    copyBtn.disabled = !output.value;
    if (output.value) setStatus(resultBox, "Resultado editado. Confira antes de copiar.", "edited");
    else setStatus(resultBox, "Resultado vazio.", "pending");
  });
  input.addEventListener("keydown", event => {
    if (event.key === "Enter" && event.ctrlKey && !event.isComposing) {
      event.preventDefault();
      cleanBtn.click();
    }
  });

  clearBtn.addEventListener("click", () => {
    input.value = "";
    clearResult();
    input.focus();
  });

  cleanBtn.addEventListener("click", async () => {
    const text = input.value;
    if (!text.trim()) {
      toast("Cole o texto primeiro.", "toast-error");
      return;
    }
    cleanBtn.disabled = true;
    try {
      const data = await postTool("/api/tools/normalize-matricula", { text });
      const details = [];
      if (data.changed_count) {
        details.push(`Ajustados: ${data.changed_count} (${formatCharacters(data.changed_chars || [])})`);
      }
      if (data.removed_count) {
        details.push(`Removidos: ${data.removed_count} (${formatCharacters(data.removed_chars || [])})`);
      }
      setResult(data.normalized, text, details.length ? details.join(" · ") : "Nenhuma alteração necessária.");
    } catch (err) {
      clearResult();
      toast("Erro ao normalizar matrícula: " + err.message, "toast-error");
    } finally {
      cleanBtn.disabled = false;
    }
  });

  orgBtn.addEventListener("click", async () => {
    if (!isLlmAvailable) {
      showLlmMissingModal();
      setStatus(aiResultBox, "Modelo de IA local ausente ou não reconhecido.", "error");
      return;
    }
    const text = input.value;
    if (!text.trim()) {
      toast("Cole o texto primeiro.", "toast-error");
      return;
    }
    orgBtn.disabled = true;
    setStatus(aiResultBox, "Reorganizando com IA local…", "pending");
    try {
      const data = await postTool("/api/tools/organize-matricula", { text });
      const v = data.verification || {};
      setResult(data.organized, text, "Resultado organizado por IA local. Revise antes de copiar.");
      setStatus(aiResultBox, v.preserved
        ? "Verificação: todos os caracteres alfanuméricos foram preservados."
        : `Atenção: ${v.missing || "Alguns"} caractere(s) alfanumérico(s) podem ter sido perdidos. Revise o resultado.`,
      v.preserved ? "success" : "warning");
    } catch (err) {
      setStatus(aiResultBox, "Erro ao organizar: " + err.message, "error");
    } finally {
      orgBtn.disabled = false;
    }
  });

  copyBtn.addEventListener("click", () => {
    if (!output.value) {
      toast("Nada para copiar ainda.", "toast-error");
      return;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(output.value)
        .then(() => toast("Copiado.", "toast-success"))
        .catch(err => {
          output.focus();
          output.select();
          toast("Não foi possível copiar (" + err.message + "). Resultado selecionado; use Ctrl+C.", "toast-error");
        });
    } else {
      output.focus();
      output.select();
      toast("Resultado selecionado; pressione Ctrl+C para copiar.", "toast-error");
    }
  });

}

async function loadOccupations() {
  try {
    const res = await apiFetch("/api/professions");
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Falha ao carregar");
    occupationsList.renderGrouped(data.professions || []);
  } catch (err) {
    occupationsList.error("Erro ao carregar ocupações.");
  }
}

function initOccupations() {
  bindCollapsible("btn-toggle-occ-list", "occ-list-body");
  bindCollapsible("btn-toggle-occ-formal", "occ-formal-list");
  bindCollapsible("btn-toggle-occ-informal", "occ-informal-list");
  const matchBtn = document.getElementById("btn-match-occupation");
  if (matchBtn) {
    matchBtn.addEventListener("click", async () => {
      const query = document.getElementById("occ-query").value.trim();
      const category = document.getElementById("occ-match-category").value || null;
      const box = document.getElementById("occ-results");
      if (!query) {
        toast("Descreva a ocupação primeiro.", "toast-error");
        return;
      }
      box.innerHTML = `<div class="empty-state"><p>Verificando na lista…</p></div>`;
      try {
        const res = await apiFetch("/api/professions/match", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ description: query, top_k: 3, category })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Falha na sugestão");
        box.innerHTML = "";
        (data.suggestions || []).forEach((s, idx) => {
          const card = document.createElement("div");
          card.className = "prof-result-card";
          const head = document.createElement("div");
          head.className = "prof-result-head";
          const num = document.createElement("span");
          num.className = "citation-num";
          num.textContent = String(idx + 1);
          const name = document.createElement("span");
          name.textContent = s.name;
          const cat = document.createElement("span");
          cat.className = "prof-cat";
          cat.textContent = s.category === "formal" ? "Formal" : "Informal";
          head.append(num, name, cat);
          const why = document.createElement("div");
          why.className = "prof-result-why";
          why.textContent = `Confiança ${Math.round(s.score * 100)}%`
            + (s.matched && s.matched.length ? ` · bateu com: ${s.matched.join(", ")}` : "");
          const foot = document.createElement("div");
          foot.className = "prof-result-foot";
          const copy = document.createElement("button");
          copy.type = "button";
          copy.className = "link-btn";
          copy.textContent = "Copiar nome";
          copy.addEventListener("click", () => {
            if (navigator.clipboard && navigator.clipboard.writeText) {
              navigator.clipboard.writeText(s.name)
                .then(() => toast("Copiado.", "toast-success"))
                .catch(() => toast("Erro ao copiar.", "toast-error"));
            }
          });
          foot.appendChild(copy);
          card.append(head, why, foot);
          box.appendChild(card);
        });
      } catch (err) {
        box.innerHTML = "";
        toast("Erro ao sugerir: " + err.message, "toast-error");
      }
    });
  }
  const showAddBtn = document.getElementById("btn-show-occ-add");
  if (showAddBtn) {
    showAddBtn.addEventListener("click", () => {
      const form = document.getElementById("occ-add-form");
      const open = form.classList.toggle("hidden");
      showAddBtn.textContent = open ? "Adicionar ocupação" : "Fechar formulário";
    });
  }
  const addBtn = document.getElementById("btn-add-occupation");
  if (addBtn) {
    addBtn.addEventListener("click", async () => {
      const name = document.getElementById("occ-name").value.trim();
      const category = document.getElementById("occ-category").value;
      const keywords = document.getElementById("occ-keywords").value.trim();
      const synonyms = document.getElementById("occ-synonyms").value.trim();
      if (!name) {
        toast("Informe o nome da ocupação.", "toast-error");
        return;
      }
      try {
        await occupationsList.post("/api/professions/add", { name, category, keywords, synonyms });
        document.getElementById("occ-name").value = "";
        document.getElementById("occ-keywords").value = "";
        document.getElementById("occ-synonyms").value = "";
        toast("Ocupação adicionada.", "toast-success");
        loadOccupations();
      } catch (err) {
        toast("Erro ao adicionar: " + err.message, "toast-error");
      }
    });
  }
  const restoreBtn = document.getElementById("btn-restore-occupations");
  if (restoreBtn) {
    restoreBtn.addEventListener("click", async () => {
      if (!await confirmDialog("Apagar suas ocupações e voltar para a lista padrão?", "Restaurar")) return;
      try {
        const data = await occupationsList.post("/api/professions/restore", {});
        toast(`Lista padrão restaurada (+${data.restored_official || 0}, −${data.removed_user || 0} suas).`, "toast-success");
        loadOccupations();
      } catch (err) {
        toast("Erro ao restaurar: " + err.message, "toast-error");
      }
    });
  }
}

// --- Glossário operacional ---
async function loadGlossary() {
  try {
    const res = await apiFetch("/api/glossary");
    const data = await res.json();
    glossaryList.render(data.glossary || {});
    const count = document.getElementById("glossary-count");
    if (count) count.textContent = `${Object.keys(data.glossary || {}).length}`;
  } catch (err) {
    glossaryList.error("Erro ao carregar glossário.");
  }
}

function initGlossaryCrud() {
  bindCollapsible("btn-toggle-glossary-list", "glossary-list-body");
  const showAdd = document.getElementById("btn-show-glossary-add");
  if (showAdd) {
    showAdd.addEventListener("click", () => {
      const form = document.getElementById("glossary-add-form");
      const open = form.classList.toggle("hidden");
      showAdd.textContent = open ? "Adicionar sigla" : "Fechar formulário";
    });
  }
  const btn = document.getElementById("btn-add-term");
  if (!btn) return;
  btn.addEventListener("click", async () => {
    const termInput = document.getElementById("gl-term");
    const defInput = document.getElementById("gl-def");
    const term = termInput.value.trim();
    const def = defInput.value.trim();
    if (!term || !def) {
      toast("Informe a sigla e a definição.", "toast-error");
      return;
    }
    try {
      await glossaryList.post("/api/glossary/add", { term, definition: def });
      termInput.value = "";
      defInput.value = "";
      toast("Sigla adicionada.", "toast-success");
      loadGlossary();
    } catch (err) {
      toast("Erro ao adicionar: " + err.message, "toast-error");
    }
  });
  const factoryResetBtn = document.getElementById("btn-factory-reset");
  if (factoryResetBtn) {
    factoryResetBtn.addEventListener("click", async () => {
      const ok = await confirmDialog("Deseja restaurar os padrões de fábrica da interface?", "Restaurar Padrões");
      if (!ok) return;
      try {
        try { localStorage.clear(); } catch (e) { /* ignore */ }
        await apiFetch("/api/prune-sessions", { method: "POST" });
        const box = document.getElementById("factory-reset-status-box");
        if (box) {
          box.className = "status-result";
          box.textContent = "Padrões de fábrica restaurados. Recarregando aplicação...";
          box.classList.remove("hidden");
        }
        toast("Configurações de fábrica restauradas.", "toast-success");
        setTimeout(() => window.location.reload(), 1000);
      } catch (err) {
        toast("Erro ao restaurar fábrica: " + err.message, "toast-error");
      }
    });
  }
}

// --- Configurações: IA local editável ---
function initSettingsIa() {
  let def = false;
  try { def = localStorage.getItem("atlas-llm-default") === "on"; } catch (e) { /* ignore */ }
  const opt = document.getElementById("opt-llm-default");
  if (opt) {
    opt.checked = isLlmAvailable && def;
    opt.addEventListener("click", (e) => {
      if (!isLlmAvailable) {
        e.preventDefault();
        opt.checked = false;
        try { localStorage.setItem("atlas-llm-default", "off"); } catch (err) {}
        showLlmMissingModal();
        return;
      }
      try { localStorage.setItem("atlas-llm-default", opt.checked ? "on" : "off"); } catch (e) { /* ignore */ }
      const toggle = document.getElementById("toggle-deep-reasoning");
      if (toggle) {
        toggle.checked = opt.checked;
      }
    });
  }

  const toggle = document.getElementById("toggle-deep-reasoning");
  if (toggle) {
    toggle.checked = isLlmAvailable && def;
    toggle.addEventListener("click", (e) => {
      if (!isLlmAvailable) {
        e.preventDefault();
        toggle.checked = false;
        showLlmMissingModal();
      }
    });
  }

  const openModelsBtn = document.getElementById("btn-open-models");
  if (openModelsBtn) {
    openModelsBtn.addEventListener("click", async () => {
      try {
        await apiFetch("/api/open-models-page", { method: "POST" });
      } catch (err) {
        toast("Erro ao abrir página de modelos: " + err.message, "toast-error");
      }
    });
  }

  const openModelsFolderBtn = document.getElementById("btn-open-models-folder");
  if (openModelsFolderBtn) {
    openModelsFolderBtn.addEventListener("click", async () => {
      try {
        await apiFetch("/api/open-models-folder", { method: "POST" });
      } catch (err) {
        toast("Erro ao abrir pasta de modelos: " + err.message, "toast-error");
      }
    });
  }
}

// --- Configurações: atualizações do Atlas ---
function initSettingsUpdates() {
  const autoToggle = document.getElementById("opt-auto-update");
  const checkButton = document.getElementById("btn-update-check");
  const downloadButton = document.getElementById("btn-update-download");
  const cancelButton = document.getElementById("btn-update-cancel");
  const stateLabels = {
    idle: "Pronto",
    unsupported: "Indisponível nesta instalação",
    checking: "Verificando",
    error: "Erro",
    up_to_date: "Atualizado",
    installer_unavailable: "Instalador indisponível",
    available: "Atualização disponível",
    downloading: "Baixando",
    scheduled: "Agendada para o encerramento",
    postponed: "Adiada",
    installed: "Instalada",
  };

  const render = (status) => {
    const current = document.getElementById("update-current-version");
    const latest = document.getElementById("update-latest-version");
    const state = document.getElementById("update-state");
    const lastCheck = document.getElementById("update-last-check");
    const message = document.getElementById("update-message");
    if (current) current.textContent = status.current_version || "—";
    if (latest) latest.textContent = status.latest_version || "—";
    if (state) state.textContent = stateLabels[status.state] || "Indisponível";
    if (lastCheck) {
      lastCheck.textContent = status.last_check
        ? new Date(status.last_check * 1000).toLocaleString()
        : "Nunca";
    }
    if (message) {
      message.textContent = status.error
        ? `${status.message || "Falha na atualização."} ${status.error}`
        : status.message || "Estado do atualizador indisponível.";
    }
    if (autoToggle) {
      autoToggle.checked = status.auto_update === true;
      autoToggle.disabled = status.supported !== true;
    }
    if (checkButton) {
      checkButton.disabled =
        status.supported !== true || status.busy === true || status.pending === true;
    }
    if (downloadButton) {
      downloadButton.classList.toggle(
        "hidden",
        status.supported !== true || status.state !== "available"
      );
      downloadButton.disabled = status.busy === true;
    }
    if (cancelButton) {
      cancelButton.classList.toggle("hidden", status.supported !== true || status.pending !== true);
    }
    if (status.busy) scheduleUpdateStatusRefresh();
  };
  document.addEventListener("atlas-update-status", event => render(event.detail));

  const getStatus = async () => {
    const response = await apiFetch("/api/updates");
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Não foi possível consultar atualizações.");
    render(data);
    return data;
  };

  const postUpdateAction = async (path, body = {}) => {
    const response = await apiFetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Não foi possível concluir a ação.");
    render(data);
    return data;
  };

  if (autoToggle) {
    autoToggle.addEventListener("change", async () => {
      const enabled = autoToggle.checked;
      autoToggle.disabled = true;
      try {
        await postUpdateAction("/api/updates/preferences", { auto_update: enabled });
      } catch (err) {
        autoToggle.checked = !enabled;
        toast("Erro ao salvar preferência de atualização: " + err.message, "toast-error");
      } finally {
        try {
          await getStatus();
        } catch (err) {
          toast("Erro ao consultar atualizações: " + err.message, "toast-error");
        }
      }
    });
  }
  if (checkButton) {
    checkButton.addEventListener("click", async () => {
      try {
        await postUpdateAction("/api/updates/check");
      } catch (err) {
        toast("Erro ao verificar atualizações: " + err.message, "toast-error");
      }
    });
  }
  if (downloadButton) {
    downloadButton.addEventListener("click", async () => {
      try {
        await postUpdateAction("/api/updates/download");
      } catch (err) {
        toast("Erro ao baixar atualização: " + err.message, "toast-error");
      }
    });
  }
  if (cancelButton) {
    cancelButton.addEventListener("click", async () => {
      try {
        await postUpdateAction("/api/updates/cancel");
      } catch (err) {
        toast("Erro ao adiar atualização: " + err.message, "toast-error");
      }
    });
  }

  getStatus().catch(err => {
    const message = document.getElementById("update-message");
    if (message) message.textContent = "Erro ao consultar atualizações: " + err.message;
  });
}

let updateStatusRefreshTimer = null;
function scheduleUpdateStatusRefresh() {
  if (updateStatusRefreshTimer !== null) return;
  updateStatusRefreshTimer = setTimeout(async () => {
    updateStatusRefreshTimer = null;
    try {
      const response = await apiFetch("/api/updates");
      const status = await response.json();
      if (response.ok) {
        const event = new CustomEvent("atlas-update-status", { detail: status });
        document.dispatchEvent(event);
      }
    } catch (err) {
      console.error("[Atlas] falha ao atualizar estado de atualização:", err);
    }
  }, 1500);
}

// --- Conversor e Exportador de Documentos ---
async function downloadConvertedDocument({ docCode, text, title, format, content_b64, filename }) {
  try {
    toast(`Gerando arquivo ${(format || "pdf").toUpperCase()}...`, "toast-info");
    const payload = { format: format || "pdf" };
    if (docCode) payload.doc_code = docCode;
    if (text) payload.content = text;
    if (title) payload.title = title;
    if (content_b64) payload.content_b64 = content_b64;
    if (filename) payload.filename = filename;

    const res = await apiFetch("/api/convert-document", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    if (!res.ok) {
      let errText = "Falha ao converter";
      try {
        const errJson = await res.json();
        errText = errJson.error || errText;
      } catch (e) {}
      throw new Error(errText);
    }

    const blob = await res.blob();
    const disposition = res.headers.get("Content-Disposition") || "";
    let outFilename = `documento.${format}`;
    const match = disposition.match(/filename="([^"]+)"/);
    if (match && match[1]) {
      outFilename = match[1];
    } else if (title) {
      outFilename = `${title.replace(/[^A-Za-z0-9_.\-]/g, "_")}.${format}`;
    }

    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = outFilename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    toast(`Arquivo ${outFilename} baixado com sucesso!`, "toast-success");
  } catch (err) {
    toast("Erro ao converter documento: " + err.message, "toast-error");
  }
}

async function promptConvertDocument(docCode, friendlyName) {
  const format = await chooseFormatDialog(friendlyName);
  if (format) downloadConvertedDocument({ docCode, title: friendlyName, format });
}

// Janela própria de formato (substitui o prompt() do navegador). Resolve com o formato ou null.
function chooseFormatDialog(name) {
  return new Promise((resolve) => {
    const overlay = document.getElementById("convert-modal");
    const form = document.getElementById("convert-form");
    const cancel = document.getElementById("convert-cancel");
    document.getElementById("convert-doc-name").textContent = name;
    overlay.classList.remove("hidden");
    form.querySelector("input:checked").focus();
    const done = (value) => {
      overlay.classList.add("hidden");
      form.removeEventListener("submit", onSubmit);
      cancel.removeEventListener("click", onCancel);
      overlay.removeEventListener("keydown", onKey);
      resolve(value);
    };
    const onSubmit = (e) => { e.preventDefault(); done(new FormData(form).get("convert-format")); };
    const onCancel = () => done(null);
    const onKey = (e) => { if (e.key === "Escape") done(null); };
    form.addEventListener("submit", onSubmit);
    cancel.addEventListener("click", onCancel);
    overlay.addEventListener("keydown", onKey);
  });
}

function initDocumentConverter() {
  const viewerSelect = document.getElementById("viewer-export-select");
  if (viewerSelect) {
    viewerSelect.addEventListener("change", () => {
      const val = viewerSelect.value;
      if (!val) return;
      if (!currentViewerDocCode) {
        toast("Nenhum documento aberto para exportar.", "toast-error");
        viewerSelect.selectedIndex = 0;
        return;
      }
      const title = document.getElementById("viewer-title").textContent || "Documento";
      downloadConvertedDocument({ docCode: currentViewerDocCode, title, format: val });
      viewerSelect.selectedIndex = 0;
    });
  }

  const btnConvertNow = document.getElementById("btn-convert-now");
  if (btnConvertNow) {
    btnConvertNow.addEventListener("click", () => {
      const docSelect = document.getElementById("conv-doc-select");
      const fmtSelect = document.getElementById("conv-target-format");
      const textInput = document.getElementById("conv-text-input");

      const docCode = docSelect ? docSelect.value : "";
      const format = fmtSelect ? fmtSelect.value : "pdf";
      const text = textInput ? textInput.value.trim() : "";

      if (!docCode && !text) {
        toast("Selecione um documento da biblioteca ou cole o texto a ser convertido.", "toast-error");
        return;
      }

      downloadConvertedDocument({ docCode, text, title: "Documento_Convertido", format });
    });
  }

  const btnConvertAttached = document.getElementById("btn-convert-attached-file");
  if (btnConvertAttached) {
    btnConvertAttached.addEventListener("click", async () => {
      const format = (document.getElementById("up-convert-target-format") || {}).value || "pdf";
      const friendlyName = (document.getElementById("up-friendly-name") || {}).value || "";
      const contentText = (document.getElementById("up-content") || {}).value || "";

      if (pendingUploadFile) {
        const b64 = await fileToBase64(pendingUploadFile);
        downloadConvertedDocument({
          filename: pendingUploadFile.name,
          content_b64: b64,
          title: friendlyName.trim() || pendingUploadFile.name,
          format: format
        });
      } else if (contentText.trim()) {
        downloadConvertedDocument({
          text: contentText.trim(),
          title: friendlyName.trim() || "Documento",
          format: format
        });
      } else {
        toast("Anexe um arquivo ou digite um conteúdo para converter.", "toast-error");
      }
    });
  }
}

// --- Amostras ---
async function handleLoadSamples() {
  try {
    await apiFetch("/api/load-samples", { method: "POST" });
    toast("Documentos de demonstração carregados.", "toast-success");
    loadCatalog();
    startLocalChat();
  } catch (err) {
    toast("Erro ao carregar amostras: " + err.message, "toast-error");
  }
}

async function handlePurgeSamples() {
  const ok = await confirmDialog("Remover todos os documentos de demonstração e manter apenas os seus?", "Remover Amostras");
  if (!ok) return;
  try {
    const res = await apiFetch("/api/purge-samples", { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Falha ao remover amostras");
    toast(`Removido(s) ${data.purged_count || 0} documento(s) de demonstração.`, "toast-success");
    loadCatalog();
  } catch (err) {
    toast("Erro ao remover amostras: " + err.message, "toast-error");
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
