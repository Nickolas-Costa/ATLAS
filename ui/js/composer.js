/* ==========================================================================
   ATLAS — Botão "+" da barra de consulta: ferramentas rápidas sem sair do chat.
   Usa o texto da caixa de pergunta como entrada; o resultado entra na conversa.
   ========================================================================== */

const COMPOSER_ACTIONS = {
  attach() {
    document.getElementById("composer-file").click();
  },

  async matricula(text) {
    if (!text) return toast("Cole o texto da matrícula na caixa de pergunta primeiro.", "toast-error");
    const data = await composerPost("/api/tools/normalize-matricula", { text });
    appendMessage("user", text);
    const changes = data.removed_count || data.changed_count
      ? `${data.removed_count} caractere(s) removido(s), ${data.changed_count} trocado(s).`
      : "Nada precisou mudar.";
    const id = appendMessage("bot", `**Matrícula normalizada** (${changes})\n\n> ${data.normalized}`);
    addCopyButton(id, data.normalized);
    return true;
  },

  async profissao(text) {
    if (!text) return toast("Descreva a ocupação na caixa de pergunta primeiro.", "toast-error");
    const data = await composerPost("/api/professions/match", { description: text, top_k: 3 });
    const list = data.suggestions || [];
    appendMessage("user", text);
    appendMessage("bot", list.length
      ? "**Profissões mais próximas**\n\n" + list.map((s, i) =>
          `- ${i + 1}. **${s.name}** (${s.category === "formal" ? "formal" : "informal"}, confiança ${Math.round(s.score * 100)}%)`).join("\n")
      : "Nenhuma profissão da lista combina com essa descrição. Tente outras palavras ou veja em Ferramentas.");
    return true;
  },

  checklist() {
    const tab = document.querySelector('.nav-tab[data-tab="mapa-view"]');
    if (tab) tab.click();
    loadMapaModule().then(() => window.AtlasMapa && window.AtlasMapa.go && window.AtlasMapa.go("checklists"));
  },
};

async function composerPost(url, body) {
  const res = await apiFetch(url, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Falha na ferramenta");
  return data;
}

function addCopyButton(msgId, value) {
  const card = document.getElementById(msgId);
  if (!card) return;
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "link-btn";
  btn.textContent = "Copiar";
  btn.addEventListener("click", () => navigator.clipboard.writeText(value).then(
    () => toast("Copiado.", "toast-success"),
    () => toast("Não foi possível copiar.", "toast-error")));
  card.querySelector(".message-body").appendChild(btn);
}

function initComposer() {
  const plus = document.getElementById("btn-composer-plus");
  const menu = document.getElementById("composer-menu");
  const input = document.getElementById("user-input");
  const file = document.getElementById("composer-file");
  if (!plus || !menu) return;
  const items = () => Array.from(menu.querySelectorAll("[role=menuitem]"));

  const setOpen = (open, focusFirst) => {
    menu.hidden = !open;
    plus.setAttribute("aria-expanded", open ? "true" : "false");
    if (open && focusFirst) items()[0].focus();
  };

  plus.addEventListener("click", () => setOpen(menu.hidden, false));
  plus.addEventListener("keydown", e => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); setOpen(true, true); }
  });
  menu.addEventListener("keydown", e => {
    const list = items();
    const i = list.indexOf(document.activeElement);
    if (e.key === "Escape") { e.preventDefault(); setOpen(false); plus.focus(); return; }
    const next = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: list.length - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    list[(next + list.length) % list.length].focus();
  });
  document.addEventListener("click", e => {
    if (!menu.hidden && !menu.contains(e.target) && !plus.contains(e.target)) setOpen(false);
  });

  menu.addEventListener("click", async e => {
    const item = e.target.closest("[data-composer]");
    if (!item) return;
    setOpen(false);
    const text = input.value.trim();
    try {
      const done = await COMPOSER_ACTIONS[item.dataset.composer](text);
      if (done) { input.value = ""; input.dispatchEvent(new Event("input")); }
    } catch (err) {
      toast(err.message, "toast-error");
    }
  });

  file.addEventListener("change", () => {
    if (file.files.length) openDocsUploadWithFiles(Array.from(file.files));
    file.value = "";
  });
}
