/* Atlas · seletor de data próprio (substitui o calendário nativo do navegador).
 * Todo <input type="date"> vira texto dd/mm/aaaa com calendário. O .value do campo continua
 * lendo e gravando AAAA-MM-DD, então quem já usava o campo não muda nada. */
(function () {
  "use strict";
  const native = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value");
  const MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
    "setembro", "outubro", "novembro", "dezembro"];
  const WEEK = ["D", "S", "T", "Q", "Q", "S", "S"];
  const WEEK_FULL = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
  const pad = n => String(n).padStart(2, "0");
  const toIso = d => d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());

  function isoToBr(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
    return m ? m[3] + "/" + m[2] + "/" + m[1] : "";
  }
  function brToIso(br) {
    const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(br || "");
    if (!m) return "";
    const d = new Date(+m[3], +m[2] - 1, +m[1]);
    return d.getMonth() === +m[2] - 1 && d.getDate() === +m[1] ? m[3] + "-" + m[2] + "-" + m[1] : "";
  }
  function maskBr(text) {
    const d = String(text || "").replace(/\D/g, "").slice(0, 8);
    return d.length > 4 ? d.slice(0, 2) + "/" + d.slice(2, 4) + "/" + d.slice(4)
      : d.length > 2 ? d.slice(0, 2) + "/" + d.slice(2) : d;
  }
  const fromIso = iso => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d); };

  // --- Popover único, reaproveitado por todos os campos ---
  let pop = null, current = null, view = null, mode = "days";

  function ensurePop() {
    if (pop) return pop;
    pop = document.createElement("div");
    pop.className = "dp-pop hidden";
    pop.setAttribute("role", "dialog");
    pop.setAttribute("aria-label", "Escolher data");
    pop.addEventListener("mousedown", e => e.preventDefault()); // mantém o foco no campo/grade
    pop.addEventListener("click", onPopClick);
    pop.addEventListener("keydown", onPopKey);
    document.body.appendChild(pop);
    document.addEventListener("mousedown", e => {
      if (current && !pop.contains(e.target) && !current.parentNode.contains(e.target)) close();
    });
    window.addEventListener("resize", close);
    document.addEventListener("scroll", e => { if (current && !pop.contains(e.target)) close(); }, true);
    return pop;
  }

  function open(input) {
    ensurePop();
    current = input;
    const iso = input.value;
    const base = iso ? fromIso(iso) : new Date();
    view = new Date(base.getFullYear(), base.getMonth(), 1);
    mode = "days";
    render();
    pop.classList.remove("hidden");
    place();
    input.setAttribute("aria-expanded", "true");
    const target = pop.querySelector('[aria-pressed="true"]') || pop.querySelector(".dp-today") || pop.querySelector(".dp-day:not(.dp-out)");
    if (target) target.focus();
  }

  function close(focusInput) {
    if (!current) return;
    pop.classList.add("hidden");
    current.setAttribute("aria-expanded", "false");
    if (focusInput) current.focus();
    current = null;
  }

  function place() {
    const r = current.getBoundingClientRect();
    const h = pop.offsetHeight, w = pop.offsetWidth;
    const top = r.bottom + 6 + h > window.innerHeight ? Math.max(8, r.top - h - 6) : r.bottom + 6;
    pop.style.top = top + "px";
    pop.style.left = Math.max(8, Math.min(r.left, window.innerWidth - w - 8)) + "px";
  }

  function render() {
    const selected = current.value;
    const today = toIso(new Date());
    let html = '<div class="dp-head">' +
      '<button type="button" class="dp-nav" data-dp="prev" aria-label="' + (mode === "days" ? "Mês anterior" : "Ano anterior") + '">‹</button>' +
      '<button type="button" class="dp-title" data-dp="mode" aria-label="Trocar entre dias e meses">' +
        (mode === "days" ? MONTHS[view.getMonth()] + " de " + view.getFullYear() : String(view.getFullYear())) + "</button>" +
      '<button type="button" class="dp-nav" data-dp="next" aria-label="' + (mode === "days" ? "Próximo mês" : "Próximo ano") + '">›</button>' +
    "</div>";
    if (mode === "months") {
      html += '<div class="dp-months">' + MONTHS.map((m, i) =>
        '<button type="button" class="dp-month' + (i === view.getMonth() ? " dp-current" : "") + '" data-month="' + i + '">' +
        m.slice(0, 3) + "</button>").join("") + "</div>";
    } else {
      html += '<div class="dp-week" aria-hidden="true">' + WEEK.map(d => "<span>" + d + "</span>").join("") + "</div><div class=\"dp-grid\">";
      const start = new Date(view.getFullYear(), view.getMonth(), 1 - view.getDay());
      for (let i = 0; i < 42; i++) {
        const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
        const iso = toIso(d);
        const cls = "dp-day" + (d.getMonth() !== view.getMonth() ? " dp-out" : "") + (iso === today ? " dp-today" : "");
        html += '<button type="button" class="' + cls + '" data-iso="' + iso + '" tabindex="-1" aria-pressed="' + (iso === selected) +
          '" aria-label="' + WEEK_FULL[d.getDay()] + ", " + d.getDate() + " de " + MONTHS[d.getMonth()] + " de " + d.getFullYear() + '">' +
          d.getDate() + "</button>";
      }
      html += "</div>";
    }
    html += '<div class="dp-foot"><button type="button" class="link-btn" data-dp="clear">Limpar</button>' +
      '<button type="button" class="link-btn" data-dp="today">Hoje</button></div>';
    pop.innerHTML = html;
    const focusable = pop.querySelector('.dp-day[aria-pressed="true"]') || pop.querySelector(".dp-day.dp-today") || pop.querySelector(".dp-day:not(.dp-out)");
    if (focusable) focusable.tabIndex = 0;
  }

  function choose(iso) {
    const input = current;
    input.value = iso;
    input.removeAttribute("aria-invalid");
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    close(true);
  }

  function shiftView(step) {
    view = mode === "days" ? new Date(view.getFullYear(), view.getMonth() + step, 1) : new Date(view.getFullYear() + step, view.getMonth(), 1);
    render();
  }

  function onPopClick(e) {
    const b = e.target.closest("button");
    if (!b) return;
    const act = b.dataset.dp;
    if (b.dataset.iso) choose(b.dataset.iso);
    else if (b.dataset.month) { view = new Date(view.getFullYear(), +b.dataset.month, 1); mode = "days"; render(); }
    else if (act === "prev") shiftView(-1);
    else if (act === "next") shiftView(1);
    else if (act === "mode") { mode = mode === "days" ? "months" : "days"; render(); }
    else if (act === "today") choose(toIso(new Date()));
    else if (act === "clear") choose("");
  }

  function onPopKey(e) {
    if (e.key === "Escape") { e.preventDefault(); close(true); return; }
    const day = e.target.closest(".dp-day");
    if (!day) return;
    const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };
    let target = null;
    if (moves[e.key] !== undefined) {
      const d = fromIso(day.dataset.iso);
      target = toIso(new Date(d.getFullYear(), d.getMonth(), d.getDate() + moves[e.key]));
    } else if (e.key === "PageUp" || e.key === "PageDown") {
      const d = fromIso(day.dataset.iso);
      target = toIso(new Date(d.getFullYear(), d.getMonth() + (e.key === "PageUp" ? -1 : 1), d.getDate()));
    } else return;
    e.preventDefault();
    const t = fromIso(target);
    if (t.getMonth() !== view.getMonth() || t.getFullYear() !== view.getFullYear()) {
      view = new Date(t.getFullYear(), t.getMonth(), 1);
      render();
    }
    const btn = pop.querySelector('[data-iso="' + target + '"]');
    if (btn) btn.focus();
  }

  function enhance(input) {
    if (input.dataset.datepicker) return;
    const initial = native.get.call(input);
    input.dataset.datepicker = "1";
    input.type = "text";
    input.inputMode = "numeric";
    input.autocomplete = "off";
    input.maxLength = 10;
    if (!input.placeholder) input.placeholder = "dd/mm/aaaa";
    input.setAttribute("aria-haspopup", "dialog");
    input.setAttribute("aria-expanded", "false");
    Object.defineProperty(input, "value", {
      configurable: true,
      get() { return brToIso(native.get.call(this)); },
      set(v) { native.set.call(this, isoToBr(v) || maskBr(v)); },
    });
    input.value = initial;

    const wrap = document.createElement("span");
    wrap.className = "dp-field";
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "dp-btn";
    btn.setAttribute("aria-label", "Abrir calendário");
    btn.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2"></rect>' +
      '<line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>';
    wrap.appendChild(btn);
    btn.addEventListener("click", () => (current === input ? close(true) : open(input)));

    input.addEventListener("input", e => {
      if (!e.isTrusted) return; // eventos disparados pelo próprio calendário
      const raw = native.get.call(input);
      const masked = maskBr(raw);
      if (masked !== raw) native.set.call(input, masked);
      input.setAttribute("aria-invalid", masked.length === 10 && !brToIso(masked) ? "true" : "false");
    });
    input.addEventListener("keydown", e => {
      if (e.key === "ArrowDown" && e.altKey) { e.preventDefault(); open(input); }
    });
  }

  function enhanceAll(root) {
    (root || document).querySelectorAll('input[type="date"]').forEach(enhance);
  }

  document.addEventListener("DOMContentLoaded", () => {
    enhanceAll(document);
    // Campos de data desenhados depois (Mapa, formulários dinâmicos) também são convertidos.
    new MutationObserver(records => {
      records.forEach(r => r.addedNodes.forEach(n => {
        if (n.nodeType !== 1) return;
        if (n.matches && n.matches('input[type="date"]')) enhance(n);
        else if (n.querySelectorAll) enhanceAll(n);
      }));
    }).observe(document.body, { childList: true, subtree: true });
  });

  window.AtlasDate = { enhance, enhanceAll, isoToBr, brToIso, maskBr };
})();
