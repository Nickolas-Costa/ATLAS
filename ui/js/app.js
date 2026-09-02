/* ==========================================================================
   CAIXA DECISÕES & RAG OFFLINE - JAVASCRIPT PRINCIPAL (SESSÕES, BUSCA E UPLOAD)
   ========================================================================== */

let currentSessionId = null;
let searchDebounceTimer = null;

document.addEventListener("DOMContentLoaded", () => {
  initTabs();
  initTheme();
  initChatSessions();
  initInstantSearch();
  initEventListeners();
  loadCatalog();
  loadGlossary();
});

// --- Gestão de Abas ---
function initTabs() {
  const tabs = document.querySelectorAll(".nav-tab");
  const panes = document.querySelectorAll(".view-pane");

  tabs.forEach(tab => {
    tab.addEventListener("click", () => {
      const target = tab.getAttribute("data-tab");

      tabs.forEach(t => t.classList.remove("active"));
      panes.forEach(p => p.classList.remove("active"));

      tab.classList.add("active");
      const activePane = document.getElementById(target);
      if (activePane) activePane.classList.add("active");

      if (target === "catalog-view") loadCatalog();
    });
  });
}

// --- Tema Claro e Escuro Simples ---
function initTheme() {
  const btn = document.getElementById("btn-toggle-theme");
  const icon = document.getElementById("theme-icon");
  const text = document.getElementById("theme-text");

  btn.addEventListener("click", () => {
    if (document.body.classList.contains("dark-theme")) {
      document.body.classList.remove("dark-theme");
      document.body.classList.add("light-theme");
      icon.textContent = "🌙";
      text.textContent = "Escuro";
    } else {
      document.body.classList.remove("light-theme");
      document.body.classList.add("dark-theme");
      icon.textContent = "☀️";
      text.textContent = "Claro";
    }
  });
}

// --- Event Listeners Centrais ---
function initEventListeners() {
  const btnSend = document.getElementById("btn-send");
  const userInput = document.getElementById("user-input");
  const btnNewChat = document.getElementById("btn-new-chat");

  btnSend.addEventListener("click", () => handleSendQuery());
  userInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSendQuery();
    }
  });

  btnNewChat.addEventListener("click", () => startNewChatSession());
  document.getElementById("btn-load-samples").addEventListener("click", handleLoadSamples);
  document.getElementById("btn-submit-upload").addEventListener("click", handleUploadCategory);
}

// --- Gestão de Sessões de Chat (Estilo ChatGPT) ---
async function initChatSessions() {
  await loadSessionsList();
  if (!currentSessionId) {
    await startNewChatSession();
  }
}

async function loadSessionsList() {
  const container = document.getElementById("sessions-container");
  try {
    const res = await fetch("/api/chat-sessions");
    const data = await res.json();
    const sessions = data.sessions || [];

    if (!sessions.length) {
      container.innerHTML = `<div style="font-size:11px; color:var(--text-muted); padding:8px;">Nenhum chat salvo.</div>`;
      return;
    }

    container.innerHTML = sessions.map(s => `
      <div class="session-item ${s.session_id === currentSessionId ? 'active' : ''}" onclick="switchSession('${s.session_id}')">
        <span style="overflow:hidden; text-overflow:ellipsis; white-space:nowrap; max-width:180px;">${escapeHtml(s.title)}</span>
        <button class="session-delete-btn" title="Excluir" onclick="event.stopPropagation(); deleteSession('${s.session_id}')">✕</button>
      </div>
    `).join("");
  } catch (err) {
    container.innerHTML = `<div class="text-danger">Erro ao carregar sessões.</div>`;
  }
}

async function startNewChatSession() {
  try {
    const res = await fetch("/api/new-session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "Nova Consulta" })
    });
    const data = await res.json();
    currentSessionId = data.session_id;

    // Limpa mensagens na tela
    document.getElementById("messages-list").innerHTML = `
      <div class="message-card bot-message">
        <div class="message-header">
          <div class="bot-badge">CAIXA IA</div>
          <span class="message-time">Pronto</span>
        </div>
        <div class="message-body">
          <p>Nova sessão de consulta iniciada. Como posso ajudar com os normativos CAIXA?</p>
        </div>
      </div>
    `;
    document.getElementById("final-decision-text").value = "";
    document.getElementById("inspector-content").innerHTML = `
      <div class="empty-inspector">
        <div class="empty-icon">🔍</div>
        <h4>Nenhuma consulta ativa</h4>
        <p>Consulte o assistente para verificar fontes e fundamentações.</p>
      </div>
    `;

    loadSessionsList();
  } catch (err) {
    console.error("Erro ao criar nova sessão:", err);
  }
}

async function switchSession(sessionId) {
  currentSessionId = sessionId;
  await loadSessionsList();

  const msgContainer = document.getElementById("messages-list");
  msgContainer.innerHTML = `<div style="padding:10px; color:var(--text-muted);">Carregando histórico...</div>`;

  try {
    const res = await fetch(`/api/chat-messages?session_id=${sessionId}`);
    const data = await res.json();
    const messages = data.messages || [];

    msgContainer.innerHTML = "";
    if (!messages.length) {
      msgContainer.innerHTML = `<div class="message-card bot-message"><div class="message-body">Chat vazio. Envie sua pergunta abaixo.</div></div>`;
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
    }
    if (lastCitations.length) {
      renderInspectorCitations({ citations: lastCitations });
    }
  } catch (err) {
    msgContainer.innerHTML = `<div class="text-danger">Erro ao carregar mensagens: ${err.message}</div>`;
  }
}

async function deleteSession(sessionId) {
  if (!confirm("Deseja realmente excluir esta conversa?")) return;
  try {
    await fetch("/api/delete-session", {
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
    alert("Erro ao excluir sessão: " + err.message);
  }
}

// --- Google dos Normativos (Busca Instantânea) ---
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
        const res = await fetch(`/api/instant-search?q=${encodeURIComponent(q)}`);
        const data = await res.json();
        renderInstantSearchResults(data, dropdown);
      } catch (err) {
        console.error("Erro na busca instantânea:", err);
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
    container.innerHTML = `<div style="padding:10px; font-size:12px; color:var(--text-muted);">Nenhum resultado encontrado para "${escapeHtml(data.query)}".</div>`;
    container.classList.remove("hidden");
    return;
  }

  let html = "";
  if (primaries.length) {
    html += `<div style="font-size:10px; font-weight:800; text-transform:uppercase; color:var(--caixa-gold); margin-bottom:4px;">Normativo Correspondente</div>`;
    primaries.forEach(p => {
      html += `
        <div class="search-result-item" onclick="selectSearchResult('${escapeHtml(p.friendly_name)}')">
          <div class="search-res-title">📁 ${escapeHtml(p.friendly_name)} [${escapeHtml(p.doc_code)}]</div>
          <div class="search-res-snippet">${escapeHtml(p.doc_title)} (${p.version_label})</div>
        </div>
      `;
    });
  }

  if (snippets.length) {
    html += `<div style="font-size:10px; font-weight:800; text-transform:uppercase; color:var(--caixa-blue-light); margin:8px 0 4px 0;">Ocorrências no Texto</div>`;
    snippets.slice(0, 5).forEach(s => {
      html += `
        <div class="search-result-item" onclick="useSuggestion('O que diz o item ${escapeHtml(s.section_title)} do ${escapeHtml(s.friendly_name)}?')">
          <div style="font-weight:600; font-size:12px; color:#ffffff;">${escapeHtml(s.friendly_name)} - ${escapeHtml(s.section_title)}</div>
          <div class="search-res-snippet">${highlightText(escapeHtml(s.snippet), data.query)}</div>
        </div>
      `;
    });
  }

  container.innerHTML = html;
  container.classList.remove("hidden");
}

function selectSearchResult(friendlyName) {
  document.getElementById("instant-results-box").classList.add("hidden");
  useSuggestion(`Quais as principais regras e limites definidos no ${friendlyName}?`);
}

function highlightText(text, query) {
  if (!query) return text;
  const regex = new RegExp(`(${query})`, 'gi');
  return text.replace(regex, '<span style="background:rgba(255,121,0,0.3); color:#fff; font-weight:bold;">$1</span>');
}

// --- Sugestão Rápida ---
function useSuggestion(text) {
  const input = document.getElementById("user-input");
  input.value = text;
  handleSendQuery();
}

// --- Envio de Pergunta para o RAG ---
async function handleSendQuery() {
  const input = document.getElementById("user-input");
  const filterSelect = document.getElementById("filter-doc-select");
  const incognito = document.getElementById("toggle-incognito").checked;
  const question = input.value.trim();

  if (!question) return;

  const friendlyFilter = filterSelect.value || null;

  appendMessage("user", question);
  input.value = "";

  const loadingId = appendMessage("bot", "Consultando normativos e verificando parâmetros vigentes...");

  const deepReasoning = document.getElementById("toggle-deep-reasoning") ? document.getElementById("toggle-deep-reasoning").checked : false;

  try {
    const res = await fetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        session_id: currentSessionId,
        save_history: !incognito,
        friendly_filter: friendlyFilter,
        use_llm: deepReasoning
      })
    });

    const data = await res.json();
    updateBotMessage(loadingId, data);
    renderInspectorCitations(data);

    if (data.final_decision) {
      document.getElementById("final-decision-text").value = data.final_decision;
    }

    if (!incognito) {
      loadSessionsList();
    }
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

  const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

  div.innerHTML = `
    <div class="message-header">
      <div class="${sender === 'bot' ? 'bot-badge' : 'user-badge'}">${sender === 'bot' ? 'CAIXA IA' : 'OPERADOR'}</div>
      <span class="message-time">${timeStr}</span>
    </div>
    <div class="message-body">${formatMarkdown(text)}</div>
  `;

  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
  return msgId;
}

function appendRenderedMessage(sender, text, timestamp) {
  const container = document.getElementById("messages-list");
  const div = document.createElement("div");
  div.className = `message-card ${sender === 'bot' ? 'bot-message' : 'user-message'}`;

  const timeStr = timestamp ? new Date(timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "";

  div.innerHTML = `
    <div class="message-header">
      <div class="${sender === 'bot' ? 'bot-badge' : 'user-badge'}">${sender === 'bot' ? 'CAIXA IA' : 'OPERADOR'}</div>
      <span class="message-time">${timeStr}</span>
    </div>
    <div class="message-body">${formatMarkdown(text)}</div>
  `;

  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
}

function updateBotMessage(msgId, data) {
  const msgEl = document.getElementById(msgId);
  if (!msgEl) return;

  const bodyEl = msgEl.querySelector(".message-body");
  bodyEl.innerHTML = formatMarkdown(data.answer);

  if (data.citations && data.citations.length > 0) {
    const citFoot = document.createElement("div");
    citFoot.style.marginTop = "10px";
    citFoot.style.fontSize = "11px";
    citFoot.style.color = "var(--caixa-gold)";
    citFoot.innerHTML = `<strong>Fontes Verificadas:</strong> ${data.active_normatives_consulted.join(", ")} | ⏱️ ${data.processing_time_ms}ms`;
    bodyEl.appendChild(citFoot);
  }
}

function renderInspectorCitations(data) {
  const container = document.getElementById("inspector-content");
  const citations = data.citations || [];

  if (!citations.length) {
    container.innerHTML = `
      <div class="empty-inspector">
        <div class="empty-icon">⚠️</div>
        <h4>Nenhum normativo aplicável</h4>
        <p>A pergunta não encontrou correspondência com os normativos vigentes no sistema.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = "";
  citations.forEach((c, idx) => {
    const card = document.createElement("div");
    card.className = "citation-card";
    card.innerHTML = `
      <div class="citation-head">
        <span>${escapeHtml(c.friendly_name || c.doc_code)}</span>
        <span style="font-size:10px; color:var(--text-muted);">Relevância: ${(c.score * 100).toFixed(0)}%</span>
      </div>
      <div style="font-size: 11.5px; font-weight: 600; color: #ffffff;">${escapeHtml(c.section_title)}</div>
      <div class="citation-snippet">${escapeHtml(c.snippet)}</div>
    `;
    container.appendChild(card);
  });
}

function copyFinalDecision() {
  const textarea = document.getElementById("final-decision-text");
  const text = textarea.value.trim();
  if (!text) {
    alert("Nenhuma decisão no quadro para copiar.");
    return;
  }
  navigator.clipboard.writeText(text).then(() => {
    alert("Decisão copiada com sucesso para a área de transferência!");
  });
}

// --- Upload por Categoria com Barra de Progresso ---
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
    alert("Por favor informe ao menos o 'Nome Amigável / Categoria' e o 'Conteúdo' do normativo.");
    return;
  }

  progressBox.classList.remove("hidden");
  statusBox.classList.add("hidden");

  // Animação de progresso para dar feedback em máquinas mais lentas
  progressFill.style.width = "25%";
  progressText.textContent = "1/4: Decodificando formatação (RTF/Texto)...";

  setTimeout(async () => {
    progressFill.style.width = "50%";
    progressText.textContent = "2/4: Verificando e excluindo versão anterior da mesma categoria...";

    try {
      const res = await fetch("/api/upload-category", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          friendly_name: friendlyName,
          code: code || friendlyName.toUpperCase().replace(" ", "_"),
          version_label: versionLabel || "v1 - Vigente",
          effective_date: effDate,
          content: content
        })
      });

      progressFill.style.width = "85%";
      progressText.textContent = "3/4: Indexando blocos no banco vetorial...";

      const data = await res.json();

      setTimeout(() => {
        progressFill.style.width = "100%";
        progressText.textContent = "4/4: Concluído!";

        let msg = `✅ ${data.message} (${data.total_chunks} chunks indexados).`;
        if (data.purged) {
          msg += ` 🗑️ Versão anterior (${data.purged.old_version_label}) excluída integralmente da memória.`;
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

// --- Catálogo de Normativos ---
async function loadCatalog() {
  const tbody = document.getElementById("catalog-table-body");
  const filterSelect = document.getElementById("filter-doc-select");

  try {
    const res = await fetch("/api/catalog?all=false");
    const data = await res.json();
    const docs = data.catalog || [];

    filterSelect.innerHTML = `<option value="">Buscar em Todas as Categorias Vigentes</option>`;
    docs.forEach(d => {
      filterSelect.innerHTML += `<option value="${escapeHtml(d.friendly_name)}">${escapeHtml(d.friendly_name)} [${escapeHtml(d.code)}]</option>`;
    });

    if (!docs.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="text-center">Nenhum normativo cadastrado. Clique em "Carregar Amostras".</td></tr>`;
      return;
    }

    tbody.innerHTML = docs.map(d => `
      <tr>
        <td><strong>${escapeHtml(d.friendly_name)}</strong></td>
        <td><code>${escapeHtml(d.code)}</code></td>
        <td>${escapeHtml(d.title)}</td>
        <td>${escapeHtml(d.version_label)}</td>
        <td>${escapeHtml(d.effective_date)}</td>
        <td>${d.total_chunks}</td>
        <td><code>${d.file_type || '.rtf'}</code></td>
      </tr>
    `).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="text-center text-danger">Erro: ${err.message}</td></tr>`;
  }
}

// --- Glossário CAIXA ---
async function loadGlossary() {
  const container = document.getElementById("glossary-container");
  try {
    const res = await fetch("/api/glossary");
    const data = await res.json();
    const glossary = data.glossary || {};

    container.innerHTML = Object.entries(glossary).map(([term, def]) => `
      <div class="glossary-card">
        <div class="glossary-term">${term}</div>
        <div class="glossary-def">${def}</div>
      </div>
    `).join("");
  } catch (err) {
    container.innerHTML = `<div>Erro ao carregar glossário.</div>`;
  }
}

// --- Carregar Amostras RTF e Outros ---
async function handleLoadSamples() {
  try {
    const res = await fetch("/api/load-samples");
    const data = await res.json();
    alert("Normativos de demonstração carregados com sucesso! (Normativo Rendas RTF, Consignado RTF e Habitação SBPE).");
    loadCatalog();
    startNewChatSession();
  } catch (err) {
    alert("Erro ao carregar amostras: " + err.message);
  }
}

// --- Utilitários ---
function formatMarkdown(text) {
  if (!text) return "";
  let html = text
    .replace(/^### (.*$)/gim, '<h3>$1</h3>')
    .replace(/^## (.*$)/gim, '<h2>$1</h2>')
    .replace(/^# (.*$)/gim, '<h1>$1</h1>')
    .replace(/\*\*(.*?)\*\*/gim, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/gim, '<em>$1</em>')
    .replace(/^> (.*$)/gim, '<blockquote>$1</blockquote>')
    .replace(/^- (.*$)/gim, '<li>$1</li>')
    .replace(/\n\n/gim, '<p></p>')
    .replace(/\n/gim, '<br>');

  return html;
}

function escapeHtml(str) {
  if (!str) return "";
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
