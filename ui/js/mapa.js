/* ==========================================================================
   ATLAS — Mapa (carregado sob demanda por loadMapaModule em app.js)
   Único global: window.AtlasMapa. Dinheiro em centavos, taxas em bps.
   ========================================================================== */
(function () {
  "use strict";

  const STATUS_LABELS = { confirmed: "Confirmada", user: "Do usuário", pending: "A confirmar" };
  const REGIONS = [["nne", "Norte e Nordeste"], ["demais", "Sul, Sudeste e Centro-Oeste"]];
  const PROGRAM_NAMES = { pro_cotista: "Pró-Cotista", sbpe: "SBPE" };
  const SUBSIDY_COPY = "Referência de elegibilidade — sujeito às condições do programa. Não é garantia de subsídio.";
  const TABS = [
    ["consulta", "Consulta"],
    ["materiais", "Materiais"],
    ["regras", "Regras"],
    ["historico", "Histórico"],
  ];
  const moneyFormat = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

  // --- Utilitários compartilhados (reaproveitados pelas próximas áreas) ---
  function esc(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatMoney(cents) {
    return cents === null || cents === undefined ? "Não configurado" : moneyFormat.format(cents / 100);
  }

  function formatRate(bps) {
    return bps === null || bps === undefined ? "Não configurada" : (bps / 100).toFixed(2).replace(".", ",") + "%";
  }

  function statusBadge(meta) {
    const m = typeof meta === "string" ? { status: meta } : (meta || {});
    const status = STATUS_LABELS[m.status] ? m.status : "pending";
    let html = '<span class="mapa-badge mapa-badge-' + status + '">' + STATUS_LABELS[status] + "</span>";
    if (m.effective_status === "aguardando_regulamentacao") {
      html += ' <span class="mapa-badge mapa-badge-waiting">Aguardando regulamentação</span>';
    }
    return html;
  }

  // "3.200,01" → 320001. Ponto só como milhar em grupos de 3 ("1.000.000"),
  // ou um único ponto com exatamente 2 decimais ("12.34"). Inválido → null.
  function parseMoneyInput(text) {
    const s = String(text === null || text === undefined ? "" : text).replace(/R\$|\s/g, "");
    const m = /^(\d+|\d{1,3}(?:\.\d{3})+)(?:,(\d{1,2}))?$/.exec(s) || /^(\d+)\.(\d{2})$/.exec(s);
    if (!m) return null;
    const cents = Number(m[1].replace(/\./g, "")) * 100 + Number((m[2] || "").padEnd(2, "0"));
    return Number.isSafeInteger(cents) ? cents : null;
  }

  function formatDate(iso) {
    const d = new Date(iso);
    return isNaN(d.getTime()) ? (iso || "") : d.toLocaleDateString("pt-BR");
  }

  async function requestJson(deps, url, options) {
    const res = await deps.apiFetch(url, options);
    let data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (!res.ok) throw new Error((data && data.error) || "Erro " + res.status);
    return data;
  }

  // --- Montagem ---
  function optionsHtml(items, selected) {
    return items.map(([value, label]) =>
      '<option value="' + esc(value) + '"' + (value === selected ? " selected" : "") + ">" + esc(label) + "</option>"
    ).join("");
  }

  function layoutHtml(state) {
    const matrix = state.snapshot.matrix;
    const tabs = TABS.map(([id, label], i) =>
      '<button type="button" class="mapa-tab" role="tab" id="mapa-tab-' + id + '" data-mapa-tab="' + id + '"' +
      ' aria-controls="mapa-panel-' + id + '" aria-selected="' + (i === 0) + '" tabindex="' + (i === 0 ? 0 : -1) + '">' + label + "</button>"
    ).join("");
    const placeholders = TABS.slice(1).map(([id, label]) =>
      '<div class="mapa-panel" role="tabpanel" id="mapa-panel-' + id + '" aria-labelledby="mapa-tab-' + id + '" tabindex="0" hidden>' +
      '<div class="empty-state mapa-placeholder"><h4>' + label + "</h4><p>Disponível em breve nesta versão.</p></div></div>"
    ).join("");
    const municipalities = [["", "Nenhum — escolher hierarquia e porte"]].concat(
      state.municipalities.map(m => [String(m.id), m.name + (m.uf ? " / " + m.uf : "")])
    );
    return (
      '<div class="mapa-tabs" role="tablist" aria-label="Áreas do Mapa">' + tabs + "</div>" +
      '<div class="mapa-panel" role="tabpanel" id="mapa-panel-consulta" aria-labelledby="mapa-tab-consulta" tabindex="0">' +
        '<div class="mapa-consulta">' +
          '<form class="panel mapa-form" novalidate>' +
            "<h3>Dados da consulta</h3>" +
            '<div class="form-group">' +
              '<label for="mapa-income">Renda familiar mensal (R$)</label>' +
              '<input id="mapa-income" type="text" inputmode="decimal" autocomplete="off" spellcheck="false" placeholder="Ex.: 3.200,01" aria-describedby="mapa-income-hint">' +
              '<span id="mapa-income-hint" class="mapa-hint">Valor bruto somado de todos os participantes.</span>' +
            "</div>" +
            '<div class="form-group"><label for="mapa-region">Região</label>' +
              '<select id="mapa-region">' + optionsHtml(REGIONS, state.region) + "</select></div>" +
            '<label class="mapa-check"><input type="checkbox" id="mapa-cotista"> <span>Cotista do FGTS (3 anos ou mais de trabalho sob o regime)</span></label>' +
            '<div class="form-group"><label for="mapa-municipality">Município salvo</label>' +
              '<select id="mapa-municipality"' + (state.municipalities.length ? "" : " disabled") + ">" + optionsHtml(municipalities, "") + "</select>" +
              (state.municipalities.length ? "" : '<span class="mapa-hint">Nenhum município salvo ainda.</span>') +
            "</div>" +
            '<div class="form-row">' +
              '<div class="form-group"><label for="mapa-hierarchy">Hierarquia urbana</label>' +
                '<select id="mapa-hierarchy">' + optionsHtml(matrix.hierarchies.map(h => [h.id, h.id + " · " + h.name]), state.cell.charAt(0)) + "</select></div>" +
              '<div class="form-group"><label for="mapa-band">Porte populacional</label>' +
                '<select id="mapa-band">' + optionsHtml(matrix.population_bands.map(b => [b.id, b.id + " · " + b.name]), state.cell.slice(1)) + "</select></div>" +
            "</div>" +
          "</form>" +
          '<section class="panel mapa-result" aria-labelledby="mapa-result-title">' +
            '<h3 id="mapa-result-title">Resultado</h3>' +
            '<div data-mapa-result aria-live="polite"></div>' +
          "</section>" +
        "</div>" +
        '<section class="mapa-block" aria-labelledby="mapa-table-title">' +
          '<div class="mapa-block-head"><h3 id="mapa-table-title">Tabela completa</h3><p data-mapa-context></p></div>' +
          '<div class="table-wrap"><table class="data-table mapa-table">' +
            "<thead><tr><th scope=\"col\">Faixa</th><th scope=\"col\">Renda familiar</th><th scope=\"col\">Taxa normal</th>" +
            "<th scope=\"col\">Taxa cotista</th><th scope=\"col\">Limite do imóvel</th><th scope=\"col\">Status</th></tr></thead>" +
            "<tbody data-mapa-rows></tbody></table></div>" +
        "</section>" +
        '<details class="mapa-matrix">' +
          "<summary>Matriz urbana completa — limite do imóvel (" + esc((matrix.applies_to || []).join(" e ")) + ")</summary>" +
          '<div class="table-wrap" data-mapa-matrix></div>' +
        "</details>" +
        '<div class="mapa-footnote" data-mapa-meta></div>' +
      "</div>" +
      placeholders
    );
  }

  function mapaMount(root, deps) {
    const state = {
      ruleset: null,
      snapshot: null,
      result: null,
      resultCents: null,
      classifyError: null,
      municipalities: [],
      region: "nne",
      cell: "D4",
      municipalityId: "",
      cotista: false,
      incomeText: "",
      snapshotSeq: 0,
      classifySeq: 0,
    };
    const $ = sel => root.querySelector(sel);

    function snapshotUrl() {
      const params = new URLSearchParams({ region: state.region, cell: state.cell });
      if (state.municipalityId) params.set("municipality_id", state.municipalityId);
      return "/api/mapa/snapshot?" + params.toString();
    }

    function incomeRange(row) {
      return formatMoney(row.income_min_cents) + " a " + formatMoney(row.income_max_cents);
    }

    function renderTable() {
      const snap = state.snapshot;
      const activeId = state.result && state.result.bracket ? state.result.bracket.id : null;
      $("[data-mapa-rows]").innerHTML = snap.rows.map(row => {
        const active = row.id === activeId;
        const limit = row.property_limit || {};
        return (
          "<tr" + (active ? ' class="mapa-row-active" aria-current="true"' : "") + ">" +
          "<td><strong>" + esc(row.group) + "</strong> · " + esc(row.sub) +
            (active ? ' <span class="mapa-tag">Faixa da consulta</span>' : "") + "</td>" +
          '<td class="mapa-num">' + incomeRange(row) + "</td>" +
          '<td class="mapa-num">' + formatRate(row.rate.normal_bps) + "</td>" +
          '<td class="mapa-num">' + (row.cotista_eligible ? formatRate(row.rate.cotista_bps) : "Não se aplica") + "</td>" +
          '<td><span class="mapa-num">' + formatMoney(limit.cents) + '</span><span class="mapa-sub">' + esc(limit.label) + "</span></td>" +
          '<td class="mapa-status">' + statusBadge(row.rate) + "</td></tr>"
        );
      }).join("");
      const region = REGIONS.find(r => r[0] === snap.region);
      $("[data-mapa-context]").textContent = (region ? region[1] : snap.region) + " · " + snap.cell_label;
    }

    function renderMatrix() {
      const matrix = state.snapshot.matrix;
      const head = matrix.population_bands.map(b => '<th scope="col">' + esc(b.name) + "</th>").join("");
      const body = matrix.hierarchies.map(h => {
        const cells = matrix.population_bands.map(b => {
          const id = h.id + b.id;
          const status = (matrix.cell_status || {})[id];
          const active = id === state.snapshot.cell;
          const cents = matrix.limits_cents[id];
          return (
            "<td" + (active ? ' class="mapa-cell-active" aria-current="true"' : "") + ">" +
            '<span class="mapa-cell-id">' + esc(id) + "</span> " +
            '<span class="mapa-num">' + (cents === null || cents === undefined ? "Não definido" : formatMoney(cents)) + "</span>" +
            (cents === null || cents === undefined || status === "pending" || status === "user"
              ? " " + statusBadge(cents === null || cents === undefined ? "pending" : status) : "") +
            (active ? ' <span class="mapa-tag">Selecionada</span>' : "") + "</td>"
          );
        }).join("");
        return '<tr><th scope="row">' + esc(h.id) + " · " + esc(h.name) + "</th>" + cells + "</tr>";
      }).join("");
      $("[data-mapa-matrix]").innerHTML =
        '<table class="data-table mapa-matrix-table"><caption class="mapa-caption">Células sem marcação: Confirmada. Fonte: ' +
        esc(matrix.meta && matrix.meta.source) + "</caption>" +
        '<thead><tr><th scope="col">Hierarquia / Porte</th>' + head + "</tr></thead><tbody>" + body + "</tbody></table>";
    }

    function renderMeta() {
      const snap = state.snapshot;
      const notes = (snap.notes || []).map(n => "<li>" + esc(n) + "</li>").join("");
      const issues = (snap.issues || []).map(i => "<li>" + esc(i.message || i) + "</li>").join("");
      $("[data-mapa-meta]").innerHTML =
        "<p>" + esc(snap.label) + " · regras atualizadas em " + esc(formatDate(snap.updated_at)) + "</p>" +
        (notes ? "<ul>" + notes + "</ul>" : "") +
        (issues ? '<p class="mapa-warning" role="alert">Há regras com problemas de validação:</p><ul>' + issues + "</ul>" : "");
    }

    function fact(label, valueHtml, detailHtml) {
      return "<div class=\"mapa-fact\"><dt>" + label + "</dt><dd>" + valueHtml +
        (detailHtml ? '<span class="mapa-sub">' + detailHtml + "</span>" : "") + "</dd></div>";
    }

    function alternativesHtml(list) {
      if (!list || !list.length) return "";
      return '<div class="mapa-alt"><h4>Alternativas</h4><ul>' + list.map(a =>
        "<li><strong>" + esc(PROGRAM_NAMES[a.program] || a.program) + "</strong> · " + formatRate(a.rate_bps) +
        (a.property_limit_cents !== null && a.property_limit_cents !== undefined ? " · limite " + formatMoney(a.property_limit_cents) : "") +
        (a.requires_cotista ? " · exige cotista" : "") + " " + statusBadge(a.status) + "</li>"
      ).join("") + "</ul></div>";
    }

    function renderResult() {
      const box = $("[data-mapa-result]");
      const r = state.result;
      if (!state.incomeText.trim()) {
        box.innerHTML = '<p class="mapa-empty">Informe a renda para ver a faixa, a taxa e o limite do imóvel.</p>';
        return;
      }
      const typed = parseMoneyInput(state.incomeText);
      if (typed === null) {
        box.innerHTML = '<p class="mapa-empty">Renda inválida. Use o formato 3.200,01.</p>';
        return;
      }
      if (state.classifyError) {
        box.innerHTML = '<p class="mapa-sub">Renda considerada: ' + formatMoney(typed) + "</p>" +
          '<p class="mapa-warning" role="alert">Não foi possível classificar: ' + esc(state.classifyError) + "</p>";
        return;
      }
      if (!r) {
        box.innerHTML = '<p class="mapa-sub">Renda considerada: ' + formatMoney(typed) + '</p><p class="mapa-empty">Classificando…</p>';
        return;
      }
      // Mostra a renda que gerou ESTE resultado (pode diferir da digitada enquanto a nova consulta corre).
      const considered = '<p class="mapa-sub">Renda considerada: ' + formatMoney(state.resultCents) + "</p>";
      const tax = state.snapshot.tax_exemption || {};
      const taxFact = fact("Isenção de impostos",
        tax.cents === null || tax.cents === undefined ? esc(tax.message || "Não configurada") : formatMoney(tax.cents),
        tax.cents === null || tax.cents === undefined ? "" : esc(tax.source));
      if (!r.bracket) {
        const top = Math.max.apply(null, state.snapshot.rows.map(row => row.income_max_cents));
        box.innerHTML =
          '<p class="mapa-headline">' + (r.above_mcmv
            ? "Renda acima do limite do Minha Casa, Minha Vida (" + formatMoney(top) + ")."
            : "Nenhuma faixa configurada para esta renda.") + "</p>" + considered +
          '<dl class="mapa-facts">' + taxFact + "</dl>" + alternativesHtml(r.alternatives);
        return;
      }
      const b = r.bracket;
      const rate = r.rate || {};
      const limit = r.property_limit || {};
      const usingCotista = state.cotista && rate.cotista_bps !== null && rate.cotista_bps !== undefined && rate.applied_bps === rate.cotista_bps;
      let rateDetail = "Normal " + formatRate(rate.normal_bps) + " · Cotista " +
        (b.cotista_eligible ? formatRate(rate.cotista_bps) : "não se aplica a esta faixa");
      if (usingCotista) rateDetail += " · redução de cotista aplicada";
      box.innerHTML =
        '<p class="mapa-headline">' + esc(b.group) + " · " + esc(b.sub) + " " + statusBadge(b.meta) + "</p>" +
        considered + '<p class="mapa-sub">Faixa de ' + incomeRange(b) + "</p>" +
        '<dl class="mapa-facts">' +
          fact("Taxa aplicada", '<span class="mapa-value">' + formatRate(rate.applied_bps) + "</span> " + statusBadge(rate), rateDetail) +
          fact("Limite do imóvel", '<span class="mapa-value">' + formatMoney(limit.cents) + "</span> " + statusBadge(limit.status), esc(limit.label)) +
          fact("Subsídio", (r.subsidy && r.subsidy.reference_eligible ? "Dentro da referência" : "Fora da referência") +
            " " + statusBadge(r.subsidy && r.subsidy.status), SUBSIDY_COPY) +
          taxFact +
        "</dl>" + alternativesHtml(r.alternatives);
    }

    function renderAll() {
      renderTable();
      renderMatrix();
      renderMeta();
      renderResult();
    }

    async function refreshSnapshot() {
      const seq = ++state.snapshotSeq;
      try {
        const snap = await requestJson(deps, snapshotUrl());
        if (seq !== state.snapshotSeq) return;
        state.snapshot = snap;
        renderAll();
      } catch (err) {
        if (seq === state.snapshotSeq) deps.toast("Mapa: " + err.message, "toast-error");
      }
    }

    async function classify() {
      const seq = ++state.classifySeq;
      const input = $("#mapa-income");
      const cents = parseMoneyInput(state.incomeText);
      const invalid = state.incomeText.trim() !== "" && cents === null;
      input.setAttribute("aria-invalid", invalid ? "true" : "false");
      $("#mapa-income-hint").textContent = invalid
        ? "Valor inválido. Use o formato 3.200,01."
        : "Valor bruto somado de todos os participantes.";
      if (cents === null) {
        state.result = null;
        state.classifyError = null;
        renderTable();
        renderResult();
        return;
      }
      try {
        const result = await requestJson(deps, "/api/mapa/classify", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ income_cents: cents, region: state.region, cotista: state.cotista, cell: state.cell }),
        });
        if (seq !== state.classifySeq) return;
        state.result = result;
        state.resultCents = cents;
        state.classifyError = null;
      } catch (err) {
        if (seq !== state.classifySeq) return;
        // Nunca deixar um resultado antigo ao lado do erro.
        state.result = null;
        state.classifyError = err.message;
        deps.toast("Mapa: " + err.message, "toast-error");
      }
      renderTable();
      renderResult();
    }

    function onLocationChange() {
      refreshSnapshot();
      classify();
    }

    function selectTab(id, focus) {
      root.querySelectorAll("[data-mapa-tab]").forEach(tab => {
        const on = tab.dataset.mapaTab === id;
        tab.setAttribute("aria-selected", on ? "true" : "false");
        tab.tabIndex = on ? 0 : -1;
        if (on && focus) tab.focus();
      });
      root.querySelectorAll(".mapa-panel").forEach(panel => {
        panel.hidden = panel.id !== "mapa-panel-" + id;
      });
    }

    function wire() {
      const tabs = Array.from(root.querySelectorAll("[data-mapa-tab]"));
      tabs.forEach(tab => tab.addEventListener("click", () => selectTab(tab.dataset.mapaTab, false)));
      $(".mapa-tabs").addEventListener("keydown", e => {
        const i = tabs.indexOf(document.activeElement);
        if (i < 0) return;
        const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
        if (next === undefined) return;
        e.preventDefault();
        selectTab(tabs[(next + tabs.length) % tabs.length].dataset.mapaTab, true);
      });

      $(".mapa-form").addEventListener("submit", e => e.preventDefault());
      let debounce = null;
      $("#mapa-income").addEventListener("input", e => {
        state.incomeText = e.target.value;
        clearTimeout(debounce);
        debounce = setTimeout(classify, 150);
      });
      $("#mapa-cotista").addEventListener("change", e => {
        state.cotista = e.target.checked;
        classify();
      });
      $("#mapa-region").addEventListener("change", e => {
        state.region = e.target.value;
        onLocationChange();
      });
      const hierarchy = $("#mapa-hierarchy");
      const band = $("#mapa-band");
      const onCell = () => {
        state.cell = hierarchy.value + band.value;
        onLocationChange();
      };
      hierarchy.addEventListener("change", onCell);
      band.addEventListener("change", onCell);
      $("#mapa-municipality").addEventListener("change", e => {
        state.municipalityId = e.target.value;
        const m = state.municipalities.find(item => String(item.id) === state.municipalityId);
        // Município salvo define região e célula; os seletores manuais ficam travados.
        [hierarchy, band, $("#mapa-region")].forEach(el => { el.disabled = !!m; });
        if (m) {
          state.region = m.region;
          state.cell = m.hierarchy + m.population_band;
          $("#mapa-region").value = m.region;
          hierarchy.value = m.hierarchy;
          band.value = m.population_band;
        }
        onLocationChange();
      });
    }

    return Promise.all([
      requestJson(deps, "/api/mapa/snapshot"),
      requestJson(deps, "/api/mapa/municipalities").catch(() => ({ municipalities: [] })),
    ]).then(([snapshot, munis]) => {
      state.snapshot = snapshot;
      state.region = snapshot.region;
      state.cell = snapshot.cell;
      state.municipalities = (munis && munis.municipalities) || [];
      root.innerHTML = layoutHtml(state);
      wire();
      renderAll();
    });
  }

  window.AtlasMapa = {
    mount: mapaMount,
    _util: { formatMoney, formatRate, statusBadge, parseMoneyInput, esc },
  };
})();
