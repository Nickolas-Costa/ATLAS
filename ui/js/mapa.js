/* ==========================================================================
   ATLAS — Mapa (carregado sob demanda por loadMapaModule em app.js)
   Único global: window.AtlasMapa. Dinheiro em centavos, taxas em bps.
   ========================================================================== */
(function () {
  "use strict";

  const STATUS_LABELS = { confirmed: "Confirmada", user: "Do usuário", pending: "A confirmar" };
  const REGIONS = [["nne", "Norte e Nordeste"], ["demais", "Sul, Sudeste e Centro-Oeste"]];
  const PROGRAM_NAMES = { mcmv: "Minha Casa, Minha Vida", pro_cotista: "Pró-Cotista", sbpe: "SBPE" };
  const SUBSIDY_COPY = "Referência de elegibilidade — sujeito às condições do programa. Não é garantia de subsídio.";
  const TABS = [
    ["consulta", "Consulta"],
    ["tabelas", "Tabelas"],
    ["checklists", "Checklists"],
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

  // 3000 bps → "30%" (percentuais de regra, sem casas fixas).
  function formatPercent(bps) {
    return (bps / 100).toLocaleString("pt-BR") + "%";
  }

  function regimeLimit(x) {
    return x.unlimited ? "Sem limite" : x.property_limit_cents === null || x.property_limit_cents === undefined
      ? "A confirmar" : "Até " + formatMoney(x.property_limit_cents);
  }

  // Campos de um regime do SBPE (SFH/SFI) mostrados na Consulta, na ordem; só os presentes nos dados.
  const REGIME_FACTS = [
    ["property_limit_cents", "Valor do imóvel", (v, x) => regimeLimit(x)],
    ["max_cet_bps", "Teto de juros (custo efetivo)", v => formatPercent(v) + " ao ano"],
    ["max_term_months", "Prazo máximo", v => v + " meses"],
    ["max_income_commitment_bps", "Parcela máxima", v => "Até " + formatPercent(v) + " da renda bruta"],
    ["max_ltv_bps", "Cota de financiamento", v => "Até " + formatPercent(v)],
    ["fgts_allowed", "Uso do FGTS", v => (v ? "Permitido" : "Não permitido")],
    ["eligible_properties", "Imóveis elegíveis", v => esc(v)],
  ];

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

  // Formata o que a pessoa digita num campo de dinheiro, ex.: "2100000" → "2.100.000".
  // Recebe o texto cru do campo e devolve o texto já formatado no padrão pt-BR,
  // que parseMoneyInput() precisa aceitar.
  function maskMoney(text) {
    let s = String(text || "").replace(/[^\d.,]/g, "");
    // Sem vírgula, ponto seguido de 1–2 dígitos no fim é decimal colado ("210000.50"); milhar tem 3.
    if (s.indexOf(",") < 0) s = s.replace(/\.(\d{1,2})$/, ",$1");
    const comma = s.indexOf(",");
    const intDigits = (comma < 0 ? s : s.slice(0, comma)).replace(/\D/g, "").replace(/^0+(?=\d)/, "");
    if (comma < 0) return intDigits.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    const dec = s.slice(comma + 1).replace(/\D/g, "").slice(0, 2);
    return (intDigits || "0").replace(/\B(?=(\d{3})+(?!\d))/g, ".") + "," + dec;
  }

  // Liga maskMoney a todo input[data-money] dentro de root. Escuta na captura, então formata
  // antes dos ouvintes do próprio campo (que leem e.target.value já formatado).
  function bindMoneyMask(root) {
    root.addEventListener("input", e => {
      const el = e.target;
      if (!el.matches || !el.matches("input[data-money]")) return;
      // Mantém o cursor depois do mesmo número de dígitos de antes.
      const digitsBefore = el.value.slice(0, el.selectionStart).replace(/\D/g, "").length;
      const next = maskMoney(el.value);
      if (next === el.value) return;
      el.value = next;
      let pos = 0;
      for (let seen = 0; pos < next.length && seen < digitsBefore; pos++) if (/\d/.test(next[pos])) seen++;
      el.setSelectionRange(pos, pos);
    }, true);
  }

  function formatDate(iso) {
    const d = new Date(iso);
    return isNaN(d.getTime()) ? (iso || "") : d.toLocaleDateString("pt-BR");
  }

  async function requestJson(deps, url, options) {
    const res = await deps.apiFetch(url, options);
    let data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (!res.ok) {
      const err = new Error((data && data.error) || "Erro " + res.status);
      err.status = res.status;
      err.issues = (data && data.issues) || null;
      throw err;
    }
    return data;
  }

  // --- Montagem ---
  function optionsHtml(items, selected) {
    return items.map(([value, label]) =>
      '<option value="' + esc(value) + '"' + (value === selected ? " selected" : "") + ">" + esc(label) + "</option>"
    ).join("");
  }

  // Cartões Sim/Não (ou Novo/Usado) como radiogroup: setas movem e escolhem, tabindex móvel.
  function choiceHtml(name, labelId, options, value) {
    const any = options.some(o => o[0] === value);
    return '<div class="mapa-choice" role="radiogroup" aria-labelledby="' + labelId + '" data-choice="' + name + '">' +
      options.map(([v, label, desc], i) => {
        const on = v === value;
        return '<button type="button" class="mapa-choice-card" role="radio" aria-checked="' + on + '" tabindex="' +
          (on || (!any && i === 0) ? 0 : -1) + '" data-value="' + esc(String(v)) + '">' +
          '<span class="mapa-choice-label">' + esc(label) + "</span>" +
          (desc ? '<span class="mapa-choice-desc">' + esc(desc) + "</span>" : "") + "</button>";
      }).join("") + "</div>";
  }
  const YES_NO = [[true, "Sim"], [false, "Não"]];
  const CONDITIONS = [["novo", "Novo", "Na planta ou com Habite-se recente"], ["usado", "Usado", "Já morado ou fora dos critérios de novo"]];
  const STEPS = [[1, "Perfil"], [2, "Imóvel"], [3, "Resultado"]];

  // Quadro de destaque: linhas terminadas em ":" viram subtítulo; as demais, itens de lista.
  function noticeHtml(n) {
    let html = "", open = false;
    (n.body || []).forEach(line => {
      if (/:$/.test(line)) {
        if (open) { html += "</ul>"; open = false; }
        html += '<p class="mapa-notice-sub">' + esc(line) + "</p>";
      } else {
        if (!open) { html += "<ul>"; open = true; }
        html += "<li>" + esc(line) + "</li>";
      }
    });
    if (open) html += "</ul>";
    return '<aside class="mapa-notice" aria-label="' + esc(n.title) + '"><h4>' + esc(n.title) + " " +
      statusBadge(n.status || (n.meta && n.meta.status)) + "</h4>" + html + "</aside>";
  }

  function readMapaSettings() {
    const get = (k, d) => { try { return localStorage.getItem(k) || d; } catch (e) { return d; } };
    return { mode: get("atlas-mapa-mode", "steps") === "single" ? "single" : "steps",
      preview: get("atlas-mapa-preview", "on") !== "off" };
  }

  function consultaHtml(state) {
    const matrix = state.snapshot.matrix;
    const el = state.snapshot.eligibility || {};
    const owns = el.owns_nearby_property;
    const steps = STEPS.map(([n, label]) =>
      '<li><button type="button" class="mapa-step-btn" data-step-go="' + n + '">' +
      '<span class="mapa-step-num" aria-hidden="true">' + n + "</span>" + label + "</button></li>").join("");
    const why = (id, text) => '<span id="' + id + '" class="mapa-why">' + esc(text) + "</span>";
    return (
      '<div class="mapa-consulta">' +
        '<nav class="mapa-steps-wrap" aria-label="Etapas da consulta"><ol class="mapa-steps">' + steps + "</ol></nav>" +
        '<div class="mapa-consulta-body">' +
          '<div class="mapa-consulta-main">' +
            '<form class="mapa-form" novalidate>' +
              '<section class="panel mapa-step" data-step="1" aria-labelledby="mapa-step1-title">' +
                '<h3 id="mapa-step1-title" tabindex="-1"><span class="mapa-step-num" aria-hidden="true">1</span>Perfil</h3>' +
                '<div class="form-group">' +
                  '<label for="mapa-income">Renda familiar bruta mensal (R$)</label>' +
                  '<input id="mapa-income" data-money type="text" inputmode="decimal" autocomplete="off" spellcheck="false" placeholder="Ex.: 3.200,01" aria-describedby="mapa-income-hint mapa-income-why">' +
                  '<span id="mapa-income-hint" class="mapa-hint">Some a renda de todos os participantes.</span>' +
                  why("mapa-income-why", "Define a faixa do programa e a taxa.") +
                "</div>" +
                '<div class="form-group">' +
                  '<span class="mapa-label" id="mapa-cotista-label">Cotista do FGTS (3 anos ou mais, somando empregos)?</span>' +
                  choiceHtml("cotista", "mapa-cotista-label", YES_NO, state.cotista) +
                  why("mapa-cotista-why", "Cotista tem taxa menor e pode usar o Pró-Cotista.") +
                "</div>" +
                (owns ? '<div class="form-group">' +
                  '<span class="mapa-label" id="mapa-owns-label">' + esc(owns.question) + "</span>" +
                  choiceHtml("owns", "mapa-owns-label", YES_NO, state.owns) +
                  why("mapa-owns-why", owns.help || "") +
                "</div>" : "") +
              "</section>" +
              '<section class="panel mapa-step" data-step="2" aria-labelledby="mapa-step2-title">' +
                '<h3 id="mapa-step2-title" tabindex="-1"><span class="mapa-step-num" aria-hidden="true">2</span>Imóvel</h3>' +
                '<div class="form-group"><label for="mapa-municipality">Município salvo</label>' +
                  '<select id="mapa-municipality"></select>' +
                  '<span id="mapa-municipality-hint" class="mapa-hint">Nenhum município salvo ainda. Cadastre em Regras.</span>' +
                  why("mapa-municipality-why", "O município define a região e o limite do imóvel.") +
                "</div>" +
                '<div class="form-group"><label for="mapa-region">Região</label>' +
                  '<select id="mapa-region">' + optionsHtml(REGIONS, state.region) + "</select></div>" +
                '<details class="mapa-adjust"><summary>Ajustar classificação urbana <span class="mapa-sub" data-mapa-cell-label></span></summary>' +
                  '<div class="form-row">' +
                    '<div class="form-group"><label for="mapa-hierarchy">Hierarquia urbana</label>' +
                      '<select id="mapa-hierarchy">' + optionsHtml(matrix.hierarchies.map(h => [h.id, h.id + " · " + h.name]), state.cell.charAt(0)) + "</select></div>" +
                    '<div class="form-group"><label for="mapa-band">Porte populacional</label>' +
                      '<select id="mapa-band">' + optionsHtml(matrix.population_bands.map(b => [b.id, b.id + " · " + b.name]), state.cell.slice(1)) + "</select></div>" +
                  "</div>" +
                "</details>" +
                '<div class="form-group">' +
                  '<span class="mapa-label" id="mapa-condition-label">O imóvel é novo ou usado?</span>' +
                  choiceHtml("condition", "mapa-condition-label", CONDITIONS, state.condition) +
                  '<div data-mapa-condition-notice></div>' +
                "</div>" +
                '<div class="form-group">' +
                  '<label for="mapa-property">Valor do imóvel (R$), opcional</label>' +
                  '<input id="mapa-property" data-money type="text" inputmode="decimal" autocomplete="off" spellcheck="false" placeholder="Ex.: 2.250.000,00" aria-describedby="mapa-property-hint">' +
                  '<span id="mapa-property-hint" class="mapa-hint">Define o enquadramento do SBPE (SFH ou SFI).</span>' +
                "</div>" +
              "</section>" +
            "</form>" +
            '<section class="panel mapa-step mapa-result" data-step="3" aria-labelledby="mapa-result-title">' +
              '<h3 id="mapa-result-title" tabindex="-1"><span class="mapa-step-num" aria-hidden="true">3</span>Resultado</h3>' +
              '<div data-mapa-result aria-live="polite"></div>' +
            "</section>" +
            '<div class="mapa-step-nav">' +
              '<button type="button" class="btn btn-ghost btn-sm" data-consulta-action="reset">Nova consulta</button>' +
              '<span class="mapa-step-nav-main">' +
                '<button type="button" class="btn btn-secondary btn-sm" data-consulta-action="back">Voltar</button>' +
                '<button type="button" class="btn btn-primary btn-sm" data-consulta-action="next">Continuar</button>' +
              "</span>" +
            "</div>" +
          "</div>" +
          '<aside class="panel mapa-preview" aria-labelledby="mapa-preview-title">' +
            '<div class="mapa-preview-head"><h3 id="mapa-preview-title">Prévia</h3>' +
              '<button type="button" class="btn btn-ghost btn-xs mapa-preview-toggle" data-consulta-action="preview-toggle" aria-expanded="false" aria-controls="mapa-preview-body">Ver detalhes</button></div>' +
            '<div id="mapa-preview-body" data-mapa-preview aria-live="polite"></div>' +
          "</aside>" +
        "</div>" +
        '<div class="mapa-footnote" data-mapa-meta></div>' +
      "</div>"
    );
  }

  function tabelasHtml(state) {
    const matrix = state.snapshot.matrix;
    return (
      '<section class="mapa-block" aria-labelledby="mapa-table-title">' +
        '<div class="mapa-block-head"><h3 id="mapa-table-title">Tabela completa</h3><p data-mapa-context></p></div>' +
        '<div class="table-wrap"><table class="data-table mapa-table">' +
          "<thead><tr><th scope=\"col\">Faixa</th><th scope=\"col\">Renda familiar</th><th scope=\"col\">Taxa normal</th>" +
          "<th scope=\"col\">Taxa cotista</th><th scope=\"col\">Limite do imóvel</th><th scope=\"col\">Status</th></tr></thead>" +
          "<tbody data-mapa-rows></tbody></table></div>" +
      "</section>" +
      '<details class="mapa-matrix" open>' +
        "<summary>Matriz urbana completa: limite do imóvel (" + esc((matrix.applies_to || []).join(" e ")) + ")</summary>" +
        '<div class="table-wrap" data-mapa-matrix></div>' +
      "</details>" +
      '<div class="mapa-footnote" data-mapa-meta></div>'
    );
  }

  function layoutHtml(state) {
    const tabs = TABS.map(([id, label], i) =>
      '<button type="button" class="mapa-tab" role="tab" id="mapa-tab-' + id + '" data-mapa-tab="' + id + '"' +
      ' aria-controls="mapa-panel-' + id + '" aria-selected="' + (i === 0) + '" tabindex="' + (i === 0 ? 0 : -1) + '">' + label + "</button>"
    ).join("");
    // Corpo inicial de cada aba (nova aba = nova entrada em TABS + aqui).
    const bodies = {
      consulta: '<div data-mapa-consulta></div>',
      tabelas: tabelasHtml(state),
      checklists: '<div data-mapa-checklists><p class="mapa-empty">Carregando checklists…</p></div>',
      materiais: '<div data-mapa-materiais><p class="mapa-empty">Carregando materiais…</p></div>',
      regras: '<div data-mapa-regras><p class="mapa-empty">Carregando regras…</p></div>',
      historico: '<div data-mapa-historico><p class="mapa-empty">Carregando histórico…</p></div>',
    };
    const panels = TABS.map(([id], i) =>
      '<div class="mapa-panel" role="tabpanel" id="mapa-panel-' + id + '" aria-labelledby="mapa-tab-' + id + '" tabindex="0"' + (i ? " hidden" : "") + ">" +
      (bodies[id] || "") + "</div>"
    ).join("");
    return '<div class="mapa-seed-wrap" data-mapa-seed hidden></div>' +
      '<div class="mapa-tabs" role="tablist" aria-label="Áreas do Mapa">' + tabs + "</div>" + panels;
  }

  function mapaMount(root, deps) {
    bindMoneyMask(root);
    const state = {
      ruleset: null,
      snapshot: null,
      result: null,
      resultCents: null,
      classifyError: null,
      municipalities: [],
      defaults: { region: "nne", cell: "D4" },
      region: "nne",
      cell: "D4",
      municipalityId: "",
      // Respostas: null = sem resposta (o motor mantém o resultado padrão).
      cotista: null,
      owns: null,
      condition: null,
      prior: null,
      incomeText: "",
      propertyText: "",
      step: 1,
      visited: 1,
      focusChoice: null,
      settings: readMapaSettings(),
      snapshotSeq: 0,
      classifySeq: 0,
    };
    const $ = sel => root.querySelector(sel);
    const $$ = sel => root.querySelectorAll(sel);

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
          '<td class="mapa-num">' + (row.cotista_eligible ? formatRate(row.rate.cotista_bps) +
            // O desconto cotista tem status próprio: só mostra quando difere do da taxa normal.
            (row.rate.cotista_status && row.rate.cotista_status !== row.rate.status ? " " + statusBadge(row.rate.cotista_status) : "") : "Não se aplica") + "</td>" +
          '<td><span class="mapa-num">' + formatMoney(limit.cents) + '</span><span class="mapa-sub">' + esc(limit.label) + "</span></td>" +
          '<td class="mapa-status">' + statusBadge(row.rate) + "</td></tr>"
        );
      }).join("");
      const region = REGIONS.find(r => r[0] === snap.region);
      $("[data-mapa-context]").textContent = (region ? region[1] : snap.region) + " · " + snap.cell_label + " (da Consulta)";
      const cellLabel = $("[data-mapa-cell-label]");
      if (cellLabel) cellLabel.textContent = snap.cell_label;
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
      const html = "<p>" + esc(snap.label) + " · regras atualizadas em " + esc(formatDate(snap.updated_at)) + "</p>" +
        (notes ? "<ul>" + notes + "</ul>" : "") +
        (issues ? '<p class="mapa-warning" role="alert">Há regras com problemas de validação:</p><ul>' + issues + "</ul>" : "");
      $$("[data-mapa-meta]").forEach(box => { box.innerHTML = html; });
    }

    function fact(label, valueHtml, detailHtml) {
      return "<div class=\"mapa-fact\"><dt>" + label + "</dt><dd>" + valueHtml +
        (detailHtml ? '<span class="mapa-sub">' + detailHtml + "</span>" : "") + "</dd></div>";
    }

    function alternativesHtml(list, title) {
      if (!list || !list.length) return "";
      return '<div class="mapa-alt"><h4>' + (title || "Alternativas") + "</h4><ul>" + list.map(a =>
        "<li><strong>" + esc(PROGRAM_NAMES[a.program] || a.program) + "</strong> · " + formatRate(a.rate_bps) +
        (!a.regime && a.property_limit_cents !== null && a.property_limit_cents !== undefined ? " · limite " + formatMoney(a.property_limit_cents) : "") +
        (a.requires_cotista ? " · exige cotista" : "") + " " + statusBadge(a.status) + "</li>"
      ).join("") + "</ul></div>";
    }

    // Enquadramento SBPE: o regime vem do classify; os parâmetros, do snapshot (dados das regras).
    function sbpeHtml(r) {
      const alt = (r.alternatives || []).find(a => a.program === "sbpe");
      const sbpe = (state.snapshot.programs || []).find(p => p.id === "sbpe") || {};
      const reg = sbpe.regimes;
      if (!alt || !alt.regime || !reg) return "";
      const chosen = alt.regime.regime;
      if (!chosen) {
        const line = k => reg[k] ? "<li><strong>" + k.toUpperCase() + "</strong> · " + regimeLimit(reg[k]) + " " + statusBadge(reg[k].meta) +
          (reg[k].eligible_properties ? '<span class="mapa-sub">' + esc(reg[k].eligible_properties) + "</span>" : "") + "</li>" : "";
        return '<div class="mapa-alt"><h4>SBPE · SFH e SFI</h4><ul>' + line("sfh") + line("sfi") + "</ul>" +
          '<p class="mapa-sub">Informe o valor do imóvel para ver o enquadramento.</p></div>';
      }
      const x = reg[chosen] || { meta: { status: "pending" } };
      const facts = REGIME_FACTS.filter(([key]) => key in x).map(([key, label, show]) => {
        const v = x[key], missing = key === "property_limit_cents" ? v === null && !x.unlimited : v === null || v === undefined;
        const cls = key === "eligible_properties" ? "" : ' class="mapa-value"'; // texto longo não vai em destaque
        return fact(label, "<span" + cls + ">" + (missing ? "A confirmar" : show(v, x)) + "</span> " +
          statusBadge(missing ? "pending" : x.meta), key === "fgts_allowed" ? esc(x.fgts_rule) : "");
      }).join("");
      return '<div class="mapa-alt"><h4>SBPE · enquadramento ' + esc(chosen.toUpperCase()) + " " + statusBadge(alt.regime.status) + "</h4>" +
        '<dl class="mapa-facts">' + facts + "</dl>" + (x.meta && x.meta.notes ? '<p class="mapa-sub">' + esc(x.meta.notes) + "</p>" : "") + "</div>";
    }

    const answer = v => v === null ? "Sem resposta" : v ? "Sim" : "Não";
    const hasOwnsQuestion = () => !!(state.snapshot.eligibility || {}).owns_nearby_property;

    function eligibilityLine(r) {
      if (!hasOwnsQuestion()) return "";
      const el = r.eligibility || {};
      const text = state.owns === null ? "Imóvel na região: sem resposta"
        : state.owns ? "Imóvel na região: sim" : "Imóvel na região: não";
      return '<p class="mapa-sub">' + text + " " + statusBadge(el.status || "pending") + "</p>";
    }

    function summaryHtml() {
      const owns = hasOwnsQuestion();
      const muni = state.municipalities.find(m => String(m.id) === state.municipalityId);
      const region = REGIONS.find(r => r[0] === state.region);
      const property = parseMoneyInput(state.propertyText);
      const rows = [
        [1, "Renda", state.incomeText.trim() ? (parseMoneyInput(state.incomeText) === null ? "Inválida" : formatMoney(parseMoneyInput(state.incomeText))) : "Sem resposta"],
        [1, "Cotista do FGTS", answer(state.cotista)],
      ].concat(owns ? [[1, "Imóvel na região", answer(state.owns)]] : []).concat([
        [2, "Local", (muni ? muni.name + " / " + muni.uf + " · " : "") + (region ? region[1] : state.region) + " · " + state.cell],
        [2, "Novo ou usado", state.condition === "novo" ? "Novo" : state.condition === "usado" ? "Usado" : "Sem resposta"],
        [2, "Valor do imóvel", property === null ? "Não informado" : formatMoney(property)],
      ]);
      return '<div class="mapa-summary"><h4>Resumo das respostas</h4><dl>' + rows.map(([step, label, value]) =>
        "<div><dt>" + label + "</dt><dd>" + esc(value) +
        ' <button type="button" class="mapa-link" data-step-go="' + step + '" aria-label="Alterar ' + esc(label.toLowerCase()) + '">Alterar</button></dd></div>'
      ).join("") + "</dl></div>";
    }

    function priorHtml(r) {
      const prior = (state.snapshot.eligibility || {}).prior_subsidy;
      if (!r.ask_prior_subsidy || !prior) return "";
      return '<div class="mapa-question"><span class="mapa-label" id="mapa-prior-label">' + esc(prior.question) + " " +
        statusBadge(prior.meta) + "</span>" + choiceHtml("prior", "mapa-prior-label", YES_NO, state.prior) +
        '<span class="mapa-why">' + esc(prior.help || "") + "</span></div>";
    }

    // Estado do resultado comum à prévia e ao Resultado: null quando ainda não há o que mostrar.
    function resultGate(box, compact) {
      if (!state.incomeText.trim()) {
        box.innerHTML = '<p class="mapa-empty">Informe a renda para ver a faixa, a taxa e o limite do imóvel.</p>' +
          (compact ? "" : '<button type="button" class="btn btn-secondary btn-sm" data-step-go="1">Ir para o Perfil</button>');
        return false;
      }
      const typed = parseMoneyInput(state.incomeText);
      if (typed === null) {
        box.innerHTML = '<p class="mapa-empty">Renda inválida. Use o formato 3.200,01.</p>';
        return false;
      }
      if (state.classifyError) {
        box.innerHTML = '<p class="mapa-sub">Renda considerada: ' + formatMoney(typed) + "</p>" +
          '<p class="mapa-warning" role="alert">Não foi possível classificar: ' + esc(state.classifyError) + "</p>";
        return false;
      }
      if (!state.result) {
        box.innerHTML = '<p class="mapa-sub">Renda considerada: ' + formatMoney(typed) + '</p><p class="mapa-empty">Classificando…</p>';
        return false;
      }
      return true;
    }

    function headline(r) {
      const el = r.eligibility || {};
      if (el.excluded_by && el.excluded_by.length) return { text: "Fora do Minha Casa, Minha Vida", detail: (el.reasons || []).join(" ") };
      if (!r.bracket) {
        const top = Math.max.apply(null, state.snapshot.rows.map(row => row.income_max_cents));
        return { text: r.above_mcmv ? "Renda acima do limite do Minha Casa, Minha Vida (" + formatMoney(top) + ")" : "Nenhuma faixa configurada para esta renda", detail: "" };
      }
      return { text: r.bracket.group + " · " + r.bracket.sub, detail: "", badge: r.bracket.meta };
    }

    function renderPreview() {
      const box = $("[data-mapa-preview]");
      if (!box || !resultGate(box, true)) return;
      const r = state.result, h = headline(r);
      const rate = r.rate || {}, limit = r.property_limit || {};
      const mcmv = r.bracket && (r.eligibility || {}).mcmv !== false;
      const sbpe = (r.alternatives || []).find(a => a.program === "sbpe");
      box.innerHTML = '<p class="mapa-preview-line"><strong>' + esc(h.text) + "</strong>" +
        (mcmv ? '<span class="mapa-preview-rate"> · ' + formatRate(rate.applied_bps) + "</span>" : "") + "</p>" +
        '<dl class="mapa-preview-facts">' +
          (mcmv ? "<div><dt>Taxa aplicada</dt><dd>" + formatRate(rate.applied_bps) + " " + statusBadge(rate.applied_status || rate.status) + "</dd></div>" +
            "<div><dt>Limite do imóvel</dt><dd>" + formatMoney(limit.cents) + " " + statusBadge(limit.status) + "</dd></div>"
            : sbpe ? "<div><dt>SBPE</dt><dd>" + formatRate(sbpe.rate_bps) + " " + statusBadge(sbpe.status) + "</dd></div>" : "") +
          (hasOwnsQuestion() ? "<div><dt>Imóvel na região</dt><dd>" + answer(state.owns) + "</dd></div>" : "") +
        "</dl>";
    }

    function renderResult() {
      const box = $("[data-mapa-result]");
      if (!resultGate(box, false)) return;
      const r = state.result, h = headline(r);
      // Mostra a renda que gerou ESTE resultado (pode diferir da digitada enquanto a nova consulta corre).
      const considered = '<p class="mapa-sub">Renda considerada: ' + formatMoney(state.resultCents) + "</p>";
      const tax = state.snapshot.tax_exemption || {};
      const taxFact = fact("Isenção de impostos",
        tax.cents === null || tax.cents === undefined ? esc(tax.message || "Não configurada") : formatMoney(tax.cents),
        tax.cents === null || tax.cents === undefined ? "" : esc(tax.source));
      const excluded = ((r.eligibility || {}).excluded_by || []).length > 0;
      const notices = (r.notices || []).map(noticeHtml).join("");
      const tail = '<div class="mapa-notices">' + notices + "</div>" + summaryHtml() +
        '<div class="mapa-result-actions"><button type="button" class="btn btn-secondary btn-sm" data-consulta-action="guia">Gerar guia</button>' +
        '<button type="button" class="btn btn-secondary btn-sm" data-consulta-action="checklists">Documentos necessários</button></div>';
      let main;
      if (!r.bracket || excluded) {
        main = '<p class="mapa-headline">' + esc(h.text) + "</p>" +
          (h.detail ? '<p class="mapa-reason">' + esc(h.detail) + " " + statusBadge((r.eligibility || {}).status) + "</p>" : "") +
          considered + (excluded && r.bracket ? '<p class="mapa-sub">Pela renda seria ' + esc(r.bracket.group + " · " + r.bracket.sub) + " (só referência).</p>" : "") +
          '<dl class="mapa-facts">' + taxFact + "</dl>" + alternativesHtml(r.alternatives, excluded ? "O que sobra" : "") + sbpeHtml(r);
      } else {
        const b = r.bracket;
        const rate = r.rate || {};
        const limit = r.property_limit || {};
        const usingCotista = state.cotista && rate.cotista_bps !== null && rate.cotista_bps !== undefined && rate.applied_bps === rate.cotista_bps;
        let rateDetail = "Normal " + formatRate(rate.normal_bps) + " · Cotista " +
          (b.cotista_eligible ? formatRate(rate.cotista_bps) : "não se aplica a esta faixa");
        if (usingCotista) rateDetail += " · redução de cotista aplicada";
        const sub = r.subsidy || {};
        const subText = sub.lost_by_prior ? "Não se aplica: subsídio já recebido" : sub.reference_eligible ? "Dentro da referência" : "Fora da referência";
        main = '<p class="mapa-headline">' + esc(h.text) + " " + statusBadge(b.meta) + "</p>" +
          eligibilityLine(r) + considered + '<p class="mapa-sub">Faixa de ' + incomeRange(b) + "</p>" +
          '<dl class="mapa-facts">' +
            fact("Taxa aplicada", '<span class="mapa-value">' + formatRate(rate.applied_bps) + "</span> " +
              statusBadge({ status: rate.applied_status || rate.status, effective_status: rate.effective_status }), rateDetail) +
            fact("Limite do imóvel", '<span class="mapa-value">' + formatMoney(limit.cents) + "</span> " + statusBadge(limit.status), esc(limit.label)) +
            fact("Subsídio", esc(subText) + " " + statusBadge(sub.status), SUBSIDY_COPY) +
            taxFact +
          "</dl>" + priorHtml(r) + alternativesHtml(r.alternatives) + sbpeHtml(r);
      }
      box.innerHTML = main + tail;
      if (state.focusChoice) {
        const el = box.querySelector('[data-choice="' + state.focusChoice + '"] [tabindex="0"]');
        if (el) el.focus();
        state.focusChoice = null;
      }
    }

    function renderConditionNotice() {
      const box = $("[data-mapa-condition-notice]");
      const list = ((state.snapshot.eligibility || {}).notices || []).filter(n => n.when === state.condition);
      box.innerHTML = list.map(noticeHtml).join("");
    }

    function renderLive() {
      renderTable();
      renderResult();
      renderPreview();
    }

    function renderAll() {
      renderTable();
      renderMatrix();
      renderMeta();
      renderResult();
      renderPreview();
    }

    // --- Etapas e configurações ---
    function applyLayout() {
      const box = $(".mapa-consulta");
      const single = state.settings.mode === "single";
      box.dataset.mode = state.settings.mode;
      box.dataset.preview = state.settings.preview ? "on" : "off";
      box.dataset.step = String(state.step);
      $$(".mapa-step").forEach(sec => { sec.hidden = !single && Number(sec.dataset.step) !== state.step; });
      // Prévia só no modo etapas, antes do Resultado (que já mostra tudo).
      $(".mapa-preview").hidden = single || !state.settings.preview || state.step === 3;
      $$("[data-step-go]").forEach(btn => {
        if (!btn.classList.contains("mapa-step-btn")) return;
        const n = Number(btn.dataset.stepGo);
        btn.disabled = n > state.visited;
        btn.classList.toggle("is-done", n < state.step || (n <= state.visited && n !== state.step));
        if (n === state.step && !single) btn.setAttribute("aria-current", "step");
        else btn.removeAttribute("aria-current");
      });
      $('[data-consulta-action="back"]').disabled = state.step === 1;
      $('[data-consulta-action="next"]').hidden = state.step === 3;
    }

    function goStep(n, focus) {
      if (state.settings.mode === "single") {
        const sec = $('.mapa-step[data-step="' + n + '"]');
        sec.scrollIntoView({ block: "start", behavior: deps.reducedMotion && deps.reducedMotion.matches ? "auto" : "smooth" });
        if (focus !== false) sec.querySelector("h3").focus({ preventScroll: true });
        return;
      }
      state.step = n;
      state.visited = Math.max(state.visited, n);
      applyLayout();
      if (focus !== false) $('.mapa-step[data-step="' + n + '"] h3').focus();
    }

    function onSettings() {
      state.settings = readMapaSettings();
      if (state.settings.mode === "single") state.visited = 3;
      applyLayout();
    }

    function setChoice(group, raw) {
      const v = group === "condition" ? raw : raw === "true";
      const key = { cotista: "cotista", owns: "owns", condition: "condition", prior: "prior" }[group];
      if (!key) return;
      state[key] = v;
      root.querySelectorAll('[data-choice="' + group + '"] [role="radio"]').forEach(b => {
        const on = b.dataset.value === String(raw);
        b.setAttribute("aria-checked", on ? "true" : "false");
        b.tabIndex = on ? 0 : -1;
      });
      if (group === "condition") renderConditionNotice();
      if (group === "prior") state.focusChoice = "prior"; // o Resultado é redesenhado: devolve o foco
      classify();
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
      const property = parseMoneyInput(state.propertyText);
      const badProperty = state.propertyText.trim() !== "" && property === null;
      $("#mapa-property").setAttribute("aria-invalid", badProperty ? "true" : "false");
      $("#mapa-property-hint").textContent = badProperty
        ? "Valor inválido. Use o formato 2.250.000,00. O SBPE é mostrado sem enquadramento."
        : "Define o enquadramento do SBPE (SFH ou SFI).";
      input.setAttribute("aria-invalid", invalid ? "true" : "false");
      $("#mapa-income-hint").textContent = invalid ? "Valor inválido. Use o formato 3.200,01."
        : cents !== null ? "Renda considerada: " + formatMoney(cents) : "Some a renda de todos os participantes.";
      if (cents === null) {
        state.result = null;
        state.classifyError = null;
        renderLive();
        return;
      }
      try {
        const result = await requestJson(deps, "/api/mapa/classify", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ income_cents: cents, region: state.region, cotista: state.cotista === true, cell: state.cell,
            property_value_cents: property, owns_nearby_property: state.owns, property_condition: state.condition,
            prior_subsidy: state.prior }),
        });
        if (seq !== state.classifySeq) return;
        state.result = result;
        state.resultCents = cents;
        state.classifyError = null;
        // R2 só existe com MCMV: fora dele, a resposta volta a "sem resposta".
        if (!result.ask_prior_subsidy) state.prior = null;
      } catch (err) {
        if (seq !== state.classifySeq) return;
        // Nunca deixar um resultado antigo ao lado do erro.
        state.result = null;
        state.classifyError = err.message;
        deps.toast("Mapa: " + err.message, "toast-error");
      }
      renderLive();
    }

    function onLocationChange() {
      refreshSnapshot();
      classify();
    }

    function applyMunicipality() {
      const m = state.municipalities.find(item => String(item.id) === state.municipalityId);
      // Município salvo define região e célula; os seletores manuais ficam travados.
      ["#mapa-hierarchy", "#mapa-band", "#mapa-region"].forEach(sel => { $(sel).disabled = !!m; });
      if (m) {
        state.region = m.region;
        state.cell = m.hierarchy + m.population_band;
        $("#mapa-region").value = m.region;
        $("#mapa-hierarchy").value = m.hierarchy;
        $("#mapa-band").value = m.population_band;
      }
    }

    function renderMunicipalityOptions(reapply) {
      const sel = $("#mapa-municipality");
      if (!state.municipalities.some(m => String(m.id) === state.municipalityId)) state.municipalityId = "";
      sel.innerHTML = optionsHtml([["", "Nenhum: escolher região e classificação"]].concat(
        state.municipalities.map(m => [String(m.id), m.name + (m.uf ? " / " + m.uf : "")])
      ), state.municipalityId);
      sel.disabled = !state.municipalities.length;
      $("#mapa-municipality-hint").hidden = !!state.municipalities.length;
      applyMunicipality();
      // Reaplica região/célula do município (pode ter sido editado ou excluído).
      if (reapply) onLocationChange();
    }

    // (Re)desenha a Consulta com o estado atual; os ouvintes são delegados em root.
    function mountConsulta() {
      $("[data-mapa-consulta]").innerHTML = consultaHtml(state);
      $("#mapa-income").value = state.incomeText;
      $("#mapa-property").value = state.propertyText;
      renderMunicipalityOptions(false);
      renderConditionNotice();
      onSettings();
    }

    function resetConsulta() {
      Object.assign(state, { cotista: null, owns: null, condition: null, prior: null, incomeText: "", propertyText: "",
        municipalityId: "", region: state.defaults.region, cell: state.defaults.cell, step: 1, visited: 1,
        result: null, resultCents: null, classifyError: null });
      mountConsulta();
      onLocationChange();
    }

    const rules = createRules(root, deps, {
      getMunicipalities: () => state.municipalities,
      setMunicipalities: list => { state.municipalities = list; renderMunicipalityOptions(true); },
      onRulesChanged: onLocationChange,
    });

    // Materiais: mapa-guia.js carregado na primeira abertura (promessa em cache).
    let guiaPromise = null;
    function ensureGuia() {
      if (!guiaPromise) {
        guiaPromise = new Promise((resolve, reject) => {
          if (window.AtlasMapa.mountMateriais) return resolve();
          const script = document.createElement("script");
          script.src = "js/mapa-guia.js";
          script.addEventListener("load", resolve);
          script.addEventListener("error", () => { script.remove(); reject(new Error("Falha ao carregar " + script.src)); });
          document.head.appendChild(script);
        }).then(() => window.AtlasMapa.mountMateriais($("[data-mapa-materiais]"), deps, {
          getMunicipalities: () => state.municipalities,
          matrix: () => state.snapshot.matrix,
        })).catch(err => {
          guiaPromise = null;
          const box = $("[data-mapa-materiais]");
          box.innerHTML = '<div class="mapa-load-error" role="alert"><span>Não foi possível carregar os materiais: ' + esc(err.message) +
            '</span><button type="button" class="btn btn-secondary btn-sm">Tentar novamente</button></div>';
          box.querySelector("button").addEventListener("click", () => ensureGuia().then(m => m && m.onShow()));
        });
      }
      return guiaPromise;
    }

    // Checklists vêm da biblioteca (vínculo feito em Documentos); recarrega a cada visita.
    function applicablePrograms() {
      const r = state.result;
      if (!r) return [];
      const excluded = ((r.eligibility || {}).excluded_by || []).length > 0;
      const ids = (r.alternatives || []).map(a => a.program);
      if (r.bracket && !excluded) ids.unshift(r.bracket.program);
      return ids;
    }

    // Checklist interativo (beta): marcações por programa ficam no localStorage deste computador.
    const CK_KEY = "atlas-checklist";
    let ckData = [];
    let ckDocs = [];
    function ckState() {
      try { return Object.assign({ client: "", checked: {} }, JSON.parse(localStorage.getItem(CK_KEY) || "{}")); }
      catch (e) { return { client: "", checked: {} }; }
    }
    function ckSave(state) { try { localStorage.setItem(CK_KEY, JSON.stringify(state)); } catch (e) { /* ignore */ } }
    const ckItemKey = (g, i) => g.title + "::" + i.text;

    function renderChecklists() {
      const box = $("[data-mapa-checklists]");
      const apply = applicablePrograms();
      const state = ckState();
      const head = '<div class="mapa-block-head"><h3>Documentos por programa <span class="soon-badge">Beta</span></h3><p>' +
        (apply.length ? "Abertos: programas que se aplicam à última consulta." : "Faça uma consulta para destacar os programas que se aplicam.") +
        "</p></div>" +
        '<div class="ck-toolbar"><label class="form-group ck-client">Cliente <input type="text" data-ck-client maxlength="80" placeholder="Opcional" value="' + esc(state.client) + '"></label>' +
        '<button type="button" class="btn btn-secondary btn-sm" data-ck-action="copy">Copiar pendentes</button>' +
        '<button type="button" class="btn btn-secondary btn-sm" data-ck-action="clear">Limpar marcações</button></div>' +
        '<p class="mapa-sub">As marcações ficam salvas só neste computador.</p>';
      box.innerHTML = head + ckData.map(p => {
        const on = apply.includes(p.program);
        const done = new Set(state.checked[p.program] || []);
        const marked = p.groups.reduce((n, g) => n + g.items.filter(i => done.has(ckItemKey(g, i))).length, 0);
        const body = p.total
          ? p.groups.map(g => "<h4>" + esc(g.title) + '</h4><ul class="ck-list">' +
              g.items.map(i => '<li><label><input type="checkbox" data-ck-program="' + esc(p.program) + '" data-ck-key="' + esc(ckItemKey(g, i)) + '"' +
                (done.has(ckItemKey(g, i)) ? " checked" : "") + "> <span>" + esc(i.text) +
                (i.conditional ? ' <span class="mapa-sub">(se aplicável)</span>' : "") + "</span></label></li>").join("") +
              "</ul>").join("") +
            '<p class="mapa-sub">Fonte: ' + esc(p.doc.friendly_name) + " [" + esc(p.doc.code) + "]" +
              (p.doc.version_label ? " · " + esc(p.doc.version_label) : "") + "</p>"
          : '<p class="mapa-empty">' + (p.category ? "O documento vinculado não tem itens de checklist reconhecíveis." :
              "Sem checklist vinculado.") + "</p>";
        const linkRow = ckDocs === null
          ? '<p class="mapa-sub">Não foi possível carregar a biblioteca. Abra a aba de novo para tentar outra vez.</p>'
          : ckDocs.length
          ? '<div class="ck-link"><label class="visually-hidden" for="ck-link-' + esc(p.program) + '">Checklist de ' + esc(p.label) + "</label>" +
            '<select id="ck-link-' + esc(p.program) + '" data-ck-link-select="' + esc(p.program) + '"><option value="">Escolha um documento da biblioteca…</option>' +
            optionsHtml(ckDocs.map(d => [d.friendly_name, d.friendly_name + " [" + d.code + "]"]), p.category || "") + "</select>" +
            '<button type="button" class="btn btn-secondary btn-sm" data-ck-action="link" data-program="' + esc(p.program) + '">' +
            (p.category ? "Trocar checklist" : "Vincular checklist") + "</button>" +
            (p.category ? '<button type="button" class="btn btn-ghost btn-sm" data-ck-action="unlink" data-program="' + esc(p.program) + '">Desvincular</button>' : "") +
            "</div>"
          : '<p class="mapa-sub">Envie o checklist para a Biblioteca para poder vinculá-lo aqui.</p>';
        const count = p.total ? marked + " de " + p.total + " entregues" : "sem itens";
        return '<details class="mapa-checklist"' + (on ? " open" : "") + ' data-ck-details="' + esc(p.program) + '"><summary>' + esc(p.label) +
          ' <span class="mapa-sub" data-ck-count>' + count + (on ? " · se aplica" : "") + "</span>" +
          (p.total ? '<progress max="' + p.total + '" value="' + marked + '" aria-label="Entregues de ' + esc(p.label) + '"></progress>' : "") +
          "</summary>" + body + linkRow + "</details>";
      }).join("");
    }

    function loadChecklists() {
      const box = $("[data-mapa-checklists]");
      if (!box.dataset.wired) {
        box.dataset.wired = "1";
        box.addEventListener("change", e => {
          const cb = e.target.closest("[data-ck-program]");
          if (!cb) return;
          const state = ckState();
          const set = new Set(state.checked[cb.dataset.ckProgram] || []);
          if (cb.checked) set.add(cb.dataset.ckKey); else set.delete(cb.dataset.ckKey);
          state.checked[cb.dataset.ckProgram] = Array.from(set);
          ckSave(state);
          const details = cb.closest("details");
          const p = ckData.find(x => x.program === cb.dataset.ckProgram);
          const marked = details.querySelectorAll("[data-ck-program]:checked").length;
          details.querySelector("progress").value = marked;
          details.querySelector("[data-ck-count]").textContent = marked + " de " + p.total + " entregues" +
            (applicablePrograms().includes(p.program) ? " · se aplica" : "");
        });
        box.addEventListener("input", e => {
          if (!e.target.matches("[data-ck-client]")) return;
          const state = ckState(); state.client = e.target.value; ckSave(state);
        });
        box.addEventListener("click", async e => {
          const btn = e.target.closest("[data-ck-action]");
          if (!btn) return;
          if (btn.dataset.ckAction === "link" || btn.dataset.ckAction === "unlink") {
            const program = btn.dataset.program;
            const select = box.querySelector('[data-ck-link-select="' + CSS.escape(program) + '"]');
            const category = btn.dataset.ckAction === "link" ? select.value : "";
            if (btn.dataset.ckAction === "link" && !category) { select.focus(); return deps.toast("Escolha o documento do checklist.", "toast-error"); }
            btn.disabled = true;
            try {
              const data = await requestJson(deps, "/api/checklists/link", {
                method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ program, category }),
              });
              ckData = data.programs || [];
              const p = ckData.find(x => x.program === program);
              renderChecklists();
              const details = box.querySelector('[data-ck-details="' + CSS.escape(program) + '"]');
              if (details) details.open = true;
              deps.toast(!p.category ? p.label + " ficou sem checklist." : p.total ? "Checklist vinculado: " + p.total + " itens." :
                "Vinculado, mas nenhum item foi reconhecido nesse documento.", p.category && !p.total ? "toast-error" : "toast-success");
            } catch (err) {
              btn.disabled = false;
              deps.toast("Não foi possível vincular: " + err.message, "toast-error");
            }
            return;
          }
          const state = ckState();
          if (btn.dataset.ckAction === "clear") {
            if (!(await deps.confirmDialog("Desmarcar todos os documentos e apagar o nome do cliente?", "Limpar"))) return;
            ckSave({ client: "", checked: {} });
            return renderChecklists();
          }
          const apply = applicablePrograms();
          const programs = ckData.filter(p => p.total && (!apply.length || apply.includes(p.program)));
          const lines = programs.map(p => {
            const done = new Set(state.checked[p.program] || []);
            const pending = p.groups.flatMap(g => g.items.filter(i => !done.has(ckItemKey(g, i))).map(i => "- " + i.text));
            return p.label + (pending.length ? ":\n" + pending.join("\n") : ": tudo entregue");
          });
          if (!lines.length) return deps.toast("Nenhum checklist com itens para copiar.", "toast-error");
          const text = (state.client ? "Documentos pendentes - " + state.client + "\n\n" : "Documentos pendentes\n\n") + lines.join("\n\n");
          navigator.clipboard.writeText(text).then(() => deps.toast("Pendências copiadas.", "toast-success"),
            () => deps.toast("Não foi possível copiar.", "toast-error"));
        });
      }
      Promise.all([requestJson(deps, "/api/checklists"), requestJson(deps, "/api/catalog?all=false").catch(() => null)]).then(([data, cat]) => {
        ckData = data.programs || [];
        ckDocs = cat ? cat.catalog || [] : null;
        renderChecklists();
      }).catch(err => {
        box.innerHTML = '<p class="mapa-empty" role="alert">Não foi possível carregar os checklists: ' + esc(err.message) + "</p>";
      });
    }

    function selectTab(id, focus) {
      if (id === "checklists") loadChecklists();
      if (id === "regras" || id === "historico") rules.ensureLoaded();
      if (id === "materiais") ensureGuia().then(m => m && m.onShow());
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

    const CONSULTA_ACTIONS = {
      "reset": () => { resetConsulta(); goStep(1); },
      "back": () => goStep(Math.max(1, state.step - 1)),
      "next": () => goStep(Math.min(3, state.step + 1)),
      "guia": () => selectTab("materiais", true),
      "checklists": () => selectTab("checklists", true),
      "preview-toggle": b => {
        const open = b.getAttribute("aria-expanded") !== "true";
        b.setAttribute("aria-expanded", open ? "true" : "false");
        b.textContent = open ? "Ocultar detalhes" : "Ver detalhes";
        $(".mapa-preview").classList.toggle("is-open", open);
      },
    };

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

      const panel = $("#mapa-panel-consulta");
      panel.addEventListener("submit", e => e.preventDefault());
      let debounce = null;
      panel.addEventListener("input", e => {
        if (e.target.id !== "mapa-income" && e.target.id !== "mapa-property") return;
        state[e.target.id === "mapa-income" ? "incomeText" : "propertyText"] = e.target.value;
        clearTimeout(debounce);
        debounce = setTimeout(classify, 150);
      });
      panel.addEventListener("change", e => {
        const id = e.target.id;
        if (id === "mapa-region") { state.region = e.target.value; onLocationChange(); }
        else if (id === "mapa-hierarchy" || id === "mapa-band") {
          state.cell = $("#mapa-hierarchy").value + $("#mapa-band").value;
          onLocationChange();
        } else if (id === "mapa-municipality") {
          state.municipalityId = e.target.value;
          applyMunicipality();
          onLocationChange();
        }
      });
      panel.addEventListener("click", e => {
        const radio = e.target.closest(".mapa-choice [role=\"radio\"]");
        if (radio) return setChoice(radio.closest(".mapa-choice").dataset.choice, radio.dataset.value);
        const go = e.target.closest("[data-step-go]");
        if (go && !go.disabled) return goStep(Number(go.dataset.stepGo));
        const act = e.target.closest("[data-consulta-action]");
        if (act && !act.disabled && CONSULTA_ACTIONS[act.dataset.consultaAction]) CONSULTA_ACTIONS[act.dataset.consultaAction](act);
      });
      panel.addEventListener("keydown", e => {
        const radio = e.target.closest && e.target.closest(".mapa-choice [role=\"radio\"]");
        if (!radio) return;
        const delta = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
        if (!delta) return;
        e.preventDefault();
        const group = radio.closest(".mapa-choice");
        const list = Array.from(group.querySelectorAll('[role="radio"]'));
        const next = list[(list.indexOf(radio) + delta + list.length) % list.length];
        setChoice(group.dataset.choice, next.dataset.value);
        next.focus();
      });
      window.addEventListener("atlas-mapa-settings", onSettings);
      window.addEventListener("storage", e => { if (e.key && e.key.startsWith("atlas-mapa-")) onSettings(); });
    }

    return Promise.all([
      requestJson(deps, "/api/mapa/snapshot"),
      requestJson(deps, "/api/mapa/municipalities").catch(() => ({ municipalities: [] })),
    ]).then(([snapshot, munis]) => {
      state.snapshot = snapshot;
      state.region = snapshot.region;
      state.cell = snapshot.cell;
      state.defaults = { region: snapshot.region, cell: snapshot.cell };
      state.municipalities = (munis && munis.municipalities) || [];
      root.innerHTML = layoutHtml(state);
      mountConsulta();
      wire();
      rules.wire();
      rules.refreshSeed();
      renderAll();
      // Atalhos de fora do módulo (Home); só existem depois de montado.
      window.AtlasMapa.go = what => {
        if (what === "tabelas" || what === "checklists") return selectTab(what, true);
        if (what === "new") { selectTab("consulta"); resetConsulta(); goStep(1, false); $("#mapa-income").focus(); }
      };
    });
  }

  // ==========================================================================
  // Regras (editor com rascunho), municípios e histórico — carregados na
  // primeira abertura de Regras/Histórico. O servidor valida e marca "user".
  // ==========================================================================
  const META_STATUS = [["confirmed", "Confirmada"], ["user", "Do usuário"], ["pending", "A confirmar"]];
  const EFFECTIVE = [["em_vigor", "Em vigor"], ["aguardando_regulamentacao", "Aguardando regulamentação"]];
  const REL_LABELS = { simples: "Relacionamento simples", plus: "Relacionamento plus", plus_one_of: "Plus — atender a um destes" };
  const PATH_WORDS = {
    brackets: "Faixas", programs: "Modalidades", urban_matrix: "Matriz urbana", subsidy: "Subsídio", notes: "notas",
    rates: "taxa", nne: "Norte e Nordeste", demais: "demais regiões", normal_bps: "normal", status: "status",
    income: "renda", income_min_cents: "renda mínima", income_max_cents: "renda máxima", cotista_eligible: "elegível a cotista",
    property_limit: "limite do imóvel", cents: "valor", meta: "fonte e status", source: "fonte", date: "data",
    effective_status: "vigência", limits_cents: "limite", cell_status: "status da célula", default_cell: "célula padrão",
    income_limit_cents: "renda limite", single_person_limit_cents: "limite unipessoal", rate_bps: "taxa",
    property_limit_cents: "limite do imóvel", cotista_discount_bps: "desconto cotista", requirements: "requisitos",
    relationship: "relacionamento", seed_version: "versão do padrão", label: "nome", id: "identificador",
    regimes: "enquadramento", sfh: "SFH", sfi: "SFI", max_cet_bps: "teto de custo efetivo", max_term_months: "prazo máximo",
    max_income_commitment_bps: "parcela máxima", max_ltv_bps: "cota máxima", fgts_allowed: "uso do FGTS",
    unlimited: "sem limite", eligible_properties: "imóveis elegíveis", fgts_rule: "regra do FGTS",
    eligibility: "Enquadramento", owns_nearby_property: "imóvel na região", prior_subsidy: "subsídio anterior",
    notices: "quadros", question: "pergunta", help: "porquê", reason: "motivo", cutoff_label: "data de corte",
    excludes: "exclui", effect: "efeito", title: "título", body: "texto", when: "quando mostrar",
  };
  const NOTICE_WHEN = [["mcmv", "Quando há MCMV"], ["novo", "Imóvel novo"], ["usado", "Imóvel usado"]];
  // Campos editáveis dos regimes do SBPE (só os presentes no regime aparecem).
  const REGIME_FIELDS = [
    ["property_limit_cents", "money", "Valor máximo do imóvel (R$)"],
    ["unlimited", "bool", "Sem limite de valor do imóvel"],
    ["max_cet_bps", "rate", "Teto de custo efetivo (% a.a.)"],
    ["max_term_months", "int", "Prazo máximo (meses)"],
    ["max_income_commitment_bps", "rate", "Parcela máxima (% da renda)"],
    ["max_ltv_bps", "rate", "Cota máxima de financiamento (%)"],
    ["fgts_allowed", "bool", "Permite uso do FGTS"],
    ["eligible_properties", "longtext", "Imóveis elegíveis"],
    ["fgts_rule", "longtext", "Regra do FGTS"],
  ];
  const plainMoney = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  // Caminhos no formato das issues do servidor: "brackets[f1-1].rates.nne.normal_bps".
  function pathTokens(path) {
    const out = [];
    String(path).replace(/\[([^\]]+)\]|([^.[\]]+)/g, (m, id, key) => { out.push(id !== undefined ? { id } : { key }); return m; });
    return out;
  }
  function pathStep(cur, t) {
    if (cur === null || cur === undefined) return undefined;
    if (t.id !== undefined) return Array.isArray(cur) ? cur.find(x => x && x.id === t.id) : undefined;
    return cur[t.key];
  }
  function getPath(obj, path) { return pathTokens(path).reduce(pathStep, obj); }
  function setPath(obj, path, value) {
    const ts = pathTokens(path);
    const last = ts.pop();
    let cur = obj;
    ts.forEach(t => {
      let next = pathStep(cur, t);
      if (next === null || next === undefined) { next = {}; cur[t.key] = next; }
      cur = next;
    });
    cur[last.key] = value;
  }
  const sameValue = (a, b) => JSON.stringify(a === undefined ? null : a) === JSON.stringify(b === undefined ? null : b);
  // Issue em "x.income" vale para "x.income_min_cents"; em "x.meta" vale para "x.meta.source".
  const pathMatches = (field, issue) => !!issue && (field === issue || field.startsWith(issue + "_") || field.startsWith(issue + "."));

  // "4,50" → 450 bps. Aceita vírgula ou ponto (não há milhar em taxa).
  function parseRateInput(text) {
    const m = /^(\d{1,3})(?:[.,](\d{1,2}))?$/.exec(String(text || "").replace(/%|\s/g, ""));
    return m ? Number(m[1]) * 100 + Number((m[2] || "").padEnd(2, "0")) : null;
  }

  function formatDateTime(iso) {
    const d = new Date(iso);
    return isNaN(d.getTime()) ? (iso || "") : d.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  }

  function pathLabel(path) {
    if (!path) return "Geral";
    return pathTokens(path).map(t => t.id !== undefined
      ? (PROGRAM_NAMES[t.id] || t.id.toUpperCase())
      : (PATH_WORDS[t.key] || t.key)).join(" › ");
  }

  function displayValue(kind, v) {
    if (kind === "money") return formatMoney(v);
    if (kind === "rate") return formatRate(v);
    if (kind === "bool") return v ? "Sim" : "Não";
    if (kind === "status") return STATUS_LABELS[v] || v || "vazio";
    if (kind === "effective") return (EFFECTIVE.find(e => e[0] === v) || [0, v || "vazio"])[1];
    if (kind === "when") return (NOTICE_WHEN.find(e => e[0] === v) || [0, v || "vazio"])[1];
    if (kind === "lines") return (v || []).length + ((v || []).length === 1 ? " item" : " itens");
    const s = v ? String(v) : "vazio";
    return s.length > 40 ? s.slice(0, 40) + "…" : s;
  }

  function diffValue(path, v) {
    if (v === null || v === undefined) return "—";
    if (typeof v === "number") return /_cents(\.|$)/.test(path) ? formatMoney(v) : /_bps$/.test(path) ? formatRate(v) : String(v);
    if (typeof v === "boolean") return v ? "Sim" : "Não";
    if (typeof v === "string") return /status$/.test(path) ? displayValue(/effective/.test(path) ? "effective" : "status", v) : v;
    if (Array.isArray(v) && v.every(x => typeof x !== "object")) return v.join("; ") || "—";
    if (v.group && v.sub) return v.group + " · " + v.sub + " (subfaixa inteira)";
    if ("normal_bps" in v) return formatRate(v.normal_bps);
    const s = JSON.stringify(v);
    return s.length > 120 ? s.slice(0, 117) + "…" : s;
  }

  function diffTableHtml(diff, beforeLabel, afterLabel) {
    if (!diff.length) return '<p class="mapa-empty">Nenhuma diferença nas regras.</p>';
    return '<p class="mapa-sub">' + diff.length + (diff.length === 1 ? " campo diferente" : " campos diferentes") + "</p>" +
      '<div class="table-wrap"><table class="data-table mapa-diff-table"><thead><tr><th scope="col">Campo</th>' +
      '<th scope="col">' + esc(beforeLabel) + '</th><th scope="col">' + esc(afterLabel) + "</th></tr></thead><tbody>" +
      diff.map(d => '<tr><th scope="row" title="' + esc(d.path) + '">' + esc(pathLabel(d.path)) + "</th>" +
        "<td>" + esc(diffValue(d.path, d.old)) + "</td><td>" + esc(diffValue(d.path, d.new)) + "</td></tr>").join("") +
      "</tbody></table></div>";
  }

  function issuesListHtml(items) {
    return "<ul>" + items.map(i => '<li class="mapa-issue-' + (i.level === "error" ? "error" : "warning") + '"><strong>' +
      (i.level === "error" ? "Erro" : "Aviso") + "</strong> · " + esc(pathLabel(i.path)) + ": " + esc(i.message) + "</li>").join("") + "</ul>";
  }

  function createRules(root, deps, hooks) {
    const rs = {
      active: null, draft: null, history: [], issues: [], parseErrors: {}, seed: null, seedOpen: false,
      loading: null, validateSeq: 0, validating: false, busy: false, diffFor: null, editingMuni: null,
    };
    const $ = sel => root.querySelector(sel);
    const post = (url, body) => requestJson(deps, url, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}),
    });
    let fieldSeq = 0;
    let validateTimer = null;
    // Seções e "Fonte e status" só ganham campos quando abertas: a lista inteira travava a tela.
    rs.openSections = new Set(["brackets"]);
    let sectionBodies = {};

    const isDirty = () => !!rs.active && !sameValue(rs.active.payload, rs.draft);
    const errorCount = () => Object.keys(rs.parseErrors).length + rs.issues.filter(i => i.level === "error").length;
    const isNewBracketPath = path => {
      const m = /^brackets\[([^\]]+)\]/.exec(path);
      return !!m && !rs.active.payload.brackets.some(b => b.id === m[1]);
    };

    // --- Campos ---
    function fieldHtml(kind, path, label, opts) {
      opts = opts || {};
      const value = getPath(rs.draft, path);
      const id = "mapa-rf-" + (++fieldSeq);
      const attrs = ' id="' + id + '" data-path="' + esc(path) + '" data-kind="' + kind + '"' +
        (opts.nullable ? " data-nullable" : "") + ' aria-describedby="' + id + '-note"' +
        (opts.inline ? ' aria-label="' + esc(label) + '"' : "");
      let control;
      if (kind === "bool") control = '<input type="checkbox"' + attrs + (value ? " checked" : "") + ">";
      else if (kind === "status" || kind === "effective" || kind === "when") {
        control = "<select" + attrs + ">" + optionsHtml(kind === "status" ? META_STATUS : kind === "when" ? NOTICE_WHEN : EFFECTIVE, value) + "</select>";
      }
      else if (kind === "lines" || kind === "longtext") {
        control = '<textarea rows="' + (kind === "lines" ? 4 : 2) + '"' + attrs + ">" + esc(kind === "lines" ? (value || []).join("\n") : value) + "</textarea>";
      } else {
        const shown = kind === "money" ? (value === null || value === undefined ? "" : plainMoney.format(value / 100))
          : kind === "rate" ? (value === null || value === undefined ? "" : (value / 100).toFixed(2).replace(".", ",")) : (value || "");
        control = '<input type="' + (kind === "date" ? "date" : "text") + '"' + attrs + (kind === "money" ? " data-money" : "") + ' value="' + esc(shown) + '"' +
          (kind === "money" || kind === "rate" ? ' inputmode="decimal" autocomplete="off" spellcheck="false"' : "") +
          (kind === "int" ? ' inputmode="numeric" autocomplete="off"' : "") +
          (opts.placeholder ? ' placeholder="' + esc(opts.placeholder) + '"' : "") + ">";
      }
      if (opts.chip) {
        return '<label class="mapa-field mapa-chip">' + control + "<span>" + esc(opts.chip) + "</span>" +
          '<span class="mapa-field-note" id="' + id + '-note"></span></label>';
      }
      return '<div class="form-group mapa-field' + (opts.inline ? " mapa-field-inline" : "") + (kind === "bool" ? " mapa-field-bool" : "") + '">' +
        (opts.inline ? "" : '<label for="' + id + '">' + esc(label) + "</label>") + control +
        '<span class="mapa-field-note" id="' + id + '-note"></span></div>';
    }

    function readField(el) {
      const kind = el.dataset.kind;
      if (kind === "bool") return { value: el.checked };
      const raw = el.value;
      if (kind === "money" || kind === "rate") {
        if (!raw.trim()) return el.hasAttribute("data-nullable") ? { value: null } : { error: "Obrigatório." };
        const v = kind === "money" ? parseMoneyInput(raw) : parseRateInput(raw);
        return v === null ? { error: "Valor inválido. Ex.: " + (kind === "money" ? "3.200,01" : "4,50") } : { value: v };
      }
      if (kind === "int") {
        if (!raw.trim()) return el.hasAttribute("data-nullable") ? { value: null } : { error: "Obrigatório." };
        return /^\d{1,4}$/.test(raw.trim()) ? { value: Number(raw.trim()) } : { error: "Valor inválido. Ex.: 420" };
      }
      if (kind === "lines") return { value: raw.split("\n").map(x => x.trim()).filter(Boolean) };
      return { value: kind === "longtext" || kind === "text" ? raw.trim() : raw };
    }

    function updateNote(el) {
      const path = el.dataset.path;
      const kind = el.dataset.kind;
      const pe = rs.parseErrors[path];
      const issues = pe ? [] : rs.issues.filter(i => pathMatches(path, i.path));
      const parts = pe ? ['<span class="mapa-note-error">' + esc(pe) + "</span>"] : issues.map(i =>
        '<span class="mapa-note-' + (i.level === "error" ? "error" : "warning") + '">' + esc(i.message) + "</span>");
      const before = getPath(rs.active.payload, path);
      const after = getPath(rs.draft, path);
      const changed = !isNewBracketPath(path) && !sameValue(before, after);
      if (changed) {
        parts.push('<span class="mapa-note-diff">Atual: ' + esc(displayValue(kind, before)) +
          (kind === "lines" || kind === "longtext" || kind === "text" ? "" : " → novo: " + esc(displayValue(kind, after))) + "</span>");
      }
      root.querySelector("#" + el.id + "-note").innerHTML = parts.join("");
      el.setAttribute("aria-invalid", pe || issues.some(i => i.level === "error") ? "true" : "false");
      el.closest(".mapa-field").classList.toggle("mapa-field-changed", changed);
    }

    function metaHtml(path, title) {
      const meta = getPath(rs.draft, path) || {};
      return '<details class="mapa-meta-edit" data-meta-path="' + esc(path) + '"><summary>' + esc(title) +
        ' <span data-meta-badge="' + esc(path) + '">' + statusBadge(meta) + "</span></summary></details>";
    }

    function metaBodyHtml(path) {
      return '<div class="mapa-meta-grid">' +
          fieldHtml("text", path + ".source", "Fonte", { placeholder: "Ex.: texto oficial, circular, URL" }) +
          fieldHtml("date", path + ".date", "Data") +
          fieldHtml("status", path + ".status", "Status") +
          fieldHtml("effective", path + ".effective_status", "Vigência") +
          '<div class="mapa-meta-wide">' + fieldHtml("longtext", path + ".notes", "Notas") + "</div>" +
        "</div>";
    }

    function sectionHtml(key, title, desc, bodyFn) {
      sectionBodies[key] = bodyFn;
      const open = rs.openSections.has(key);
      return '<details class="mapa-block mapa-rules-section" data-section="' + key + '"' + (open ? " open" : "") + ">" +
        '<summary class="mapa-block-head"><h3>' + esc(title) + "</h3>" + (desc ? "<p>" + esc(desc) + "</p>" : "") + "</summary>" +
        '<div class="mapa-section-body">' + (open ? bodyFn() : "") + "</div></details>";
    }

    // Preenche uma seção ou um "Fonte e status" na primeira vez que é aberto.
    function onToggle(d) {
      if (d.dataset.section) {
        if (!d.open) { rs.openSections.delete(d.dataset.section); return; }
        rs.openSections.add(d.dataset.section);
        const body = d.querySelector(":scope > .mapa-section-body");
        if (body.childElementCount || !sectionBodies[d.dataset.section]) return;
        body.innerHTML = sectionBodies[d.dataset.section]();
        body.querySelectorAll("[data-path]").forEach(updateNote);
      } else if (d.dataset.metaPath && d.open && !d.querySelector(".mapa-meta-grid")) {
        d.insertAdjacentHTML("beforeend", metaBodyHtml(d.dataset.metaPath));
        d.querySelectorAll("[data-path]").forEach(updateNote);
      }
    }

    // --- Editor ---
    function bracketRows(b, siblings, regions, cols) {
      const p = "brackets[" + b.id + "]";
      const name = b.group + " · " + b.sub;
      const fixed = b.property_limit.kind === "fixed";
      return "<tr>" +
        '<th scope="row">' + esc(b.sub) + ' <span class="mapa-cell-id">' + esc(b.id) + "</span>" +
          (isNewBracketPath(p) ? ' <span class="mapa-tag">Nova</span>' : "") + "</th>" +
        "<td>" + fieldHtml("money", p + ".income_min_cents", "Renda mínima — " + name, { inline: true }) + "</td>" +
        "<td>" + fieldHtml("money", p + ".income_max_cents", "Renda máxima — " + name, { inline: true }) + "</td>" +
        regions.map(r => "<td>" + fieldHtml("rate", p + ".rates." + r.id + ".normal_bps", "Taxa normal " + r.name + " — " + name,
          { inline: true, nullable: true }) + "</td>").join("") +
        "<td>" + (fixed ? fieldHtml("money", p + ".property_limit.cents", "Limite do imóvel — " + name, { inline: true })
          : '<span class="mapa-sub">Matriz urbana</span>') + "</td>" +
        '<td class="mapa-td-act"><button type="button" class="btn btn-ghost btn-xs" data-action="remove-sub" data-id="' + esc(b.id) + '"' +
          (siblings < 2 ? " disabled" : "") + ' aria-label="Remover ' + esc(name) + '">Remover</button></td></tr>' +
        '<tr class="mapa-meta-row"><td colspan="' + cols + '">' + metaHtml(p + ".meta", "Fonte e status de " + name) +
          (fixed ? metaHtml(p + ".property_limit.meta", "Fonte e status do limite do imóvel") : "") + "</td></tr>";
    }

    function renderEditor() {
      fieldSeq = 0;
      sectionBodies = {};
      rs.parseErrors = {}; // campos são redesenhados com o valor do rascunho: erro de digitação antigo não vale mais
      const d = rs.draft;
      const regions = d.regions;
      const cols = 5 + regions.length;
      const groups = [];
      d.brackets.forEach(b => {
        let g = groups.find(x => x.name === b.group);
        if (!g) groups.push(g = { name: b.group, items: [] });
        g.items.push(b);
      });
      const bracketTable = () =>
        '<div class="table-wrap"><table class="data-table mapa-rules-table"><colgroup><col class="c-sub"><col class="c-money"><col class="c-money">' +
        regions.map(() => '<col class="c-rate">').join("") + '<col class="c-limit"><col class="c-act"></colgroup>' +
        '<thead><tr><th scope="col" rowspan="2">Subfaixa</th><th scope="colgroup" colspan="2" class="mapa-th-group">Renda familiar (R$)</th>' +
        '<th scope="colgroup" colspan="' + regions.length + '" class="mapa-th-group">Taxa normal (% a.a.)</th>' +
        '<th scope="col" rowspan="2" class="mapa-num">Limite do imóvel (R$)</th><th scope="col" rowspan="2"><span class="visually-hidden">Ações</span></th></tr>' +
        '<tr><th scope="col" class="mapa-num">Mínima</th><th scope="col" class="mapa-num">Máxima</th>' +
        regions.map(r => '<th scope="col" class="mapa-num">' + esc(r.name) + "</th>").join("") + "</tr></thead>" +
        groups.map(g => '<tbody><tr class="mapa-group-row"><th scope="rowgroup" colspan="' + (cols - 1) + '">' + esc(g.name) + "</th>" +
          '<td class="mapa-td-act"><button type="button" class="btn btn-secondary btn-xs" data-action="add-sub" data-group="' + esc(g.name) + '">Adicionar subfaixa</button></td></tr>' +
          g.items.map(b => bracketRows(b, g.items.length, regions, cols)).join("") + "</tbody>").join("") +
        "</table></div>";

      // Desconto de cotista: valor e em quais subfaixas vale, numa faixa acima da tabela.
      const cotistaBar = () => {
        const progs = d.programs.filter(p => "cotista_discount_bps" in p);
        const rate = progs.map(p => fieldHtml("rate", "programs[" + p.id + "].cotista_discount_bps", "Desconto de cotista (p.p.)")).join("");
        // "Fonte e status" numa linha própria: aberto, seus campos precisam da largura toda.
        const meta = progs.map(p => metaHtml("programs[" + p.id + "].meta", "Fonte e status do desconto")).join("");
        return '<div class="mapa-cotista-bar"><div class="mapa-cotista-rate">' + rate + "</div>" +
          '<fieldset class="mapa-cotista-subs"><legend>Desconto vale para</legend>' +
          groups.map(g => '<div class="mapa-chip-group"><span class="mapa-chip-label">' + esc(g.name) + "</span>" +
            // Mesma regra do validate() em mapa/engine.py; marcada num rascunho antigo, o chip aparece para desmarcar.
            (g.name === "Faixa 4" && !g.items.some(b => b.cotista_eligible)
              ? '<span class="mapa-sub">Sem desconto de cotista nesta faixa.</span>'
              : g.items.map(b => fieldHtml("bool", "brackets[" + b.id + "].cotista_eligible",
                "Desconto de cotista — " + b.group + " · " + b.sub, { chip: b.sub })).join("")) + "</div>").join("") +
          '</fieldset><div class="mapa-cotista-meta">' + meta + "</div></div>";
      };

      const m = d.urban_matrix;
      const matrix = () => '<div class="table-wrap"><table class="data-table mapa-rules-matrix"><thead><tr><th scope="col">Hierarquia / Porte</th>' +
        m.population_bands.map(b => '<th scope="col">' + esc(b.id + " · " + b.name) + "</th>").join("") + "</tr></thead><tbody>" +
        m.hierarchies.map(h => '<tr><th scope="row">' + esc(h.id + " · " + h.name) + "</th>" + m.population_bands.map(b => {
          const id = h.id + b.id;
          const st = m.cell_status[id];
          return "<td>" + fieldHtml("money", "urban_matrix.limits_cents." + id, "Limite " + id + " — " + h.name + ", " + b.name,
            { inline: true, nullable: true, placeholder: "Não definido" }) +
            (st === "pending" || st === "user" ? statusBadge(st) : "") + "</td>";
        }).join("") + "</tr>").join("") + "</tbody></table></div>" +
        '<p class="mapa-hint">Vale para ' + esc((m.applies_to || []).join(" e ")) + '. Campo vazio = "Não definido". Células alteradas passam a "Do usuário" ao salvar.</p>' +
        metaHtml("urban_matrix.meta", "Fonte e status da matriz");

      const subsidy = () => '<div class="mapa-rules-grid">' +
        fieldHtml("money", "subsidy.income_limit_cents", "Renda familiar limite (R$)") +
        fieldHtml("money", "subsidy.single_person_limit_cents", "Limite para família unipessoal (R$)") + "</div>" +
        '<p class="mapa-hint">' + esc(SUBSIDY_COPY) + "</p>" + metaHtml("subsidy.meta", "Fonte e status do subsídio");

      const programs = () => d.programs.filter(p => "rate_bps" in p).map(p => {
        const base = "programs[" + p.id + "]";
        const lists = (Array.isArray(p.requirements) ? [["requirements", "Requisitos (um por linha)"]] : [])
          .concat(Object.keys(p.relationship || {}).map(k => ["relationship." + k, (REL_LABELS[k] || k) + " (um por linha)"]));
        const regimes = Object.keys(p.regimes || {}).map(k => {
          const rb = base + ".regimes." + k, r = p.regimes[k] || {}, name = k.toUpperCase();
          const fields = REGIME_FIELDS.filter(([key]) => key in r);
          return '<h5 class="mapa-regime-title">Enquadramento ' + esc(name) + "</h5>" +
            '<div class="mapa-rules-grid">' + fields.filter(f => f[1] !== "longtext").map(([key, kind, label]) =>
              fieldHtml(kind, rb + "." + key, label + " — " + name, { nullable: true, placeholder: key === "property_limit_cents" ? (r.unlimited ? "Sem limite" : "Não configurado") : "" })).join("") + "</div>" +
            fields.filter(f => f[1] === "longtext").map(([key, , label]) => fieldHtml("longtext", rb + "." + key, label + " — " + name)).join("") +
            metaHtml(rb + ".meta", "Fonte e status do " + name);
        }).join("");
        return '<div class="mapa-program"><h4>' + esc(PROGRAM_NAMES[p.id] || p.name) + "</h4>" +
          '<div class="mapa-rules-grid">' + fieldHtml("rate", base + ".rate_bps", "Taxa (% a.a.)") +
          ("property_limit_cents" in p ? fieldHtml("money", base + ".property_limit_cents", "Limite do imóvel (R$)", { nullable: true }) : "") +
          "</div>" + lists.map(([k, label]) => fieldHtml("lines", base + "." + k, label)).join("") +
          metaHtml(base + ".meta", "Fonte e status de " + (PROGRAM_NAMES[p.id] || p.name)) + regimes + "</div>";
      }).join("");

      const el = d.eligibility;
      const question = (key, title, extra) => {
        const base = "eligibility." + key;
        return '<div class="mapa-program"><h4>' + esc(title) + "</h4>" +
          fieldHtml("text", base + ".question", "Pergunta") + extra +
          fieldHtml("longtext", base + ".help", "Porquê (linha cinza abaixo da pergunta)") +
          fieldHtml("longtext", base + ".reason", "Motivo mostrado no resultado") +
          metaHtml(base + ".meta", "Fonte e status: " + title) + "</div>";
      };
      const eligibility = () => !el
        ? '<p class="mapa-hint">Estas regras ainda não têm perguntas e quadros. Aplique as novas regras padrão (aviso no topo do Mapa) para recebê-los.</p>'
        : (el.owns_nearby_property ? question("owns_nearby_property", "Imóvel na região (tira do MCMV e do Pró-Cotista)", "") : "") +
          (el.prior_subsidy ? question("prior_subsidy", "Subsídio já recebido (só tira o subsídio)",
            '<div class="mapa-rules-grid">' + fieldHtml("text", "eligibility.prior_subsidy.cutoff_label", "Data de corte") + "</div>") : "") +
          (el.notices || []).map(n => {
            const base = "eligibility.notices[" + n.id + "]";
            return '<div class="mapa-program"><h4>Quadro: ' + esc(n.title) + "</h4>" +
              '<div class="mapa-rules-grid">' + fieldHtml("text", base + ".title", "Título") +
              fieldHtml("when", base + ".when", "Quando mostrar") + "</div>" +
              fieldHtml("lines", base + ".body", "Texto (uma linha por item; termine com dois-pontos para subtítulo)") +
              metaHtml(base + ".meta", "Fonte e status do quadro") + "</div>";
          }).join("");

      $("[data-rules-editor]").innerHTML =
        '<div class="mapa-rules-bar">' +
          '<p data-bar-status aria-live="polite"></p>' +
          '<div class="mapa-actions">' +
            '<button type="button" class="btn btn-ghost btn-sm" data-action="restore-default">Restaurar padrão</button>' +
            '<button type="button" class="btn btn-secondary btn-sm" data-action="discard">Descartar alterações</button>' +
            '<button type="button" class="btn btn-primary btn-sm" data-action="save">Salvar versão</button>' +
          "</div>" +
        "</div>" +
        '<p class="mapa-hint">Nada muda na Consulta até salvar. Ao salvar, cada item alterado passa a "Do usuário", ' +
          "a menos que você mesmo mude o status dele em \"Fonte e status\" (por exemplo, para Confirmada, informando a fonte).</p>" +
        '<div class="mapa-issues" data-rules-issues aria-live="polite" hidden></div>' +
        sectionHtml("brackets", "Faixas e taxas", "Taxas normais (não cotista), em % ao ano. Taxa vazia = não configurada.",
          () => cotistaBar() + bracketTable()) +
        sectionHtml("matrix", "Matriz urbana", "Limite do imóvel por hierarquia urbana e porte populacional.", matrix) +
        sectionHtml("subsidy", "Subsídio", "Renda limite e família unipessoal.", subsidy) +
        sectionHtml("programs", "Modalidades", "Alternativas mostradas na Consulta.", programs) +
        sectionHtml("eligibility", "Enquadramento", "Perguntas e quadros de destaque da Consulta.", eligibility) +
        sectionHtml("notes", "Notas", "Exibidas no rodapé da Consulta.",
          () => '<div class="mapa-rules-notes">' + fieldHtml("lines", "notes", "Notas gerais (uma por linha)") + "</div>");
      refreshNotes();
    }

    function refreshNotes() {
      if (!rs.active || !$("[data-rules-editor] .mapa-rules-bar")) return;
      root.querySelectorAll("[data-rules-editor] [data-path]").forEach(updateNote);
      const items = Object.entries(rs.parseErrors).map(([path, message]) => ({ level: "error", path, message })).concat(rs.issues);
      const box = $("[data-rules-issues]");
      box.hidden = !items.length;
      box.innerHTML = items.length ? issuesListHtml(items) : "";
      renderBar();
    }

    function renderBar() {
      const status = $("[data-bar-status]");
      if (!status) return;
      const dirty = isDirty();
      const errors = errorCount();
      const warnings = rs.issues.length - rs.issues.filter(i => i.level === "error").length;
      let text = "Versão ativa v" + rs.active.version + " · " + (dirty ? "alterações não salvas" : "sem alterações");
      if (rs.validating) text += " · validando…";
      else if (errors) text += " · " + errors + (errors === 1 ? " erro impede" : " erros impedem") + " salvar";
      else if (warnings) text += " · " + warnings + (warnings === 1 ? " aviso" : " avisos");
      status.textContent = text;
      $('[data-action="save"]').disabled = !dirty || errors > 0 || rs.busy || rs.validating;
      $('[data-action="discard"]').disabled = !dirty || rs.busy;
      $('[data-action="restore-default"]').disabled = rs.busy;
    }

    function onFieldChange(el) {
      const path = el.dataset.path;
      const r = readField(el);
      if (r.error) {
        rs.parseErrors[path] = r.error;
      } else {
        delete rs.parseErrors[path];
        const rate = /^(.*\.rates\.[^.]+)\.normal_bps$/.exec(path);
        const current = rate && getPath(rs.active.payload, rate[1]);
        if (rate && r.value === null) setPath(rs.draft, rate[1], null);
        else if (rate && current && current.normal_bps === r.value) setPath(rs.draft, rate[1], structuredClone(current));
        else {
          setPath(rs.draft, path, r.value);
          // O "status" próprio da taxa (seed) não tem campo no editor: editar o valor o dispensa.
          if (rate) delete getPath(rs.draft, rate[1]).status;
        }
        const meta = /^(.*\.meta)\.(status|effective_status)$/.exec(path);
        if (meta) root.querySelector('[data-meta-badge="' + CSS.escape(meta[1]) + '"]').innerHTML = statusBadge(getPath(rs.draft, meta[1]));
      }
      updateNote(el);
      scheduleValidate();
    }

    function scheduleValidate() {
      clearTimeout(validateTimer);
      rs.validating = true;
      ++rs.validateSeq; // invalida resposta em voo de um rascunho anterior
      refreshNotes();
      validateTimer = setTimeout(validateNow, 300);
    }

    async function validateNow() {
      clearTimeout(validateTimer);
      const seq = ++rs.validateSeq;
      rs.validating = true;
      renderBar();
      let issues;
      try {
        issues = (await post("/api/mapa/ruleset/validate", { payload: rs.draft })).issues || [];
      } catch (err) {
        issues = err.issues || [{ level: "error", path: "", message: "Não foi possível validar: " + err.message }];
      }
      if (seq !== rs.validateSeq) return;
      rs.validating = false;
      rs.issues = issues;
      refreshNotes();
    }

    function addSub(group) {
      const list = rs.draft.brackets;
      const items = list.filter(b => b.group === group);
      const last = items[items.length - 1];
      const prefix = last.id.replace(/\d+$/, "");
      const n = Math.max.apply(null, list.filter(b => b.id.startsWith(prefix)).map(b => Number(b.id.slice(prefix.length)) || 0)) + 1;
      const nb = structuredClone(last);
      nb.id = prefix + n;
      nb.sub = "Sub " + n;
      nb.income_min_cents = nb.income_max_cents = last.income_max_cents + 1;
      nb.meta = Object.assign({}, nb.meta, { source: "", status: "user", notes: "" });
      if (nb.property_limit.meta) Object.assign(nb.property_limit.meta, { source: "", status: "user", notes: "" });
      list.splice(list.indexOf(last) + 1, 0, nb);
      renderEditor();
      scheduleValidate();
      const input = root.querySelector('[data-path="brackets[' + CSS.escape(nb.id) + '].income_max_cents"]');
      if (input) input.focus();
    }

    function removeSub(id) {
      rs.draft.brackets = rs.draft.brackets.filter(b => b.id !== id);
      renderEditor();
      scheduleValidate();
    }

    async function discard() {
      if (!(await deps.confirmDialog("Descartar todas as alterações não salvas?", "Descartar"))) return;
      rs.draft = structuredClone(rs.active.payload);
      rs.parseErrors = {};
      renderEditor();
      validateNow();
    }

    // Toda mudança de versão passa por aqui: recarrega editor, histórico, aviso do padrão e Consulta.
    async function mutate(call, okMsg) {
      rs.busy = true;
      renderBar();
      try {
        const v = await call();
        deps.toast(okMsg + " Versão " + v.version + " ativa.", "toast-success");
        await reload();
        refreshSeed();
        hooks.onRulesChanged();
        return { ok: true };
      } catch (err) {
        deps.toast("Mapa: " + err.message, "toast-error");
        return { ok: false, err };
      } finally {
        rs.busy = false;
        renderBar();
      }
    }

    async function restoreDefault(fromSeed) {
      const msg = (fromSeed
        ? "Aplicar as novas regras padrão do app? "
        : "Restaurar as regras padrão do app? ") +
        "Será criada uma nova versão; as anteriores continuam no Histórico." +
        (isDirty() ? " As alterações não salvas no editor serão descartadas." : "");
      if (!(await deps.confirmDialog(msg, fromSeed ? "Aplicar" : "Restaurar padrão"))) return;
      await mutate(() => post("/api/mapa/ruleset/restore-default"), fromSeed ? "Novas regras padrão aplicadas." : "Regras padrão restauradas.");
    }

    function openSave() {
      const dlg = $("[data-save-dialog]");
      const input = dlg.querySelector("input");
      input.value = "";
      dlg.showModal();
      input.focus();
    }

    async function saveWithNote(note) {
      if (!note) return;
      const res = await mutate(() => post("/api/mapa/ruleset/save", { payload: rs.draft, note }), "Versão salva.");
      if (!res.ok && res.err.issues) {
        rs.issues = res.err.issues;
        refreshNotes();
      }
    }

    // --- Municípios (salvos na hora; fora do versionamento) ---
    function renderMunis() {
      const box = $("[data-rules-munis]");
      if (!box || !rs.active) return;
      const list = hooks.getMunicipalities();
      const m = rs.active.payload.urban_matrix;
      const hName = id => (m.hierarchies.find(h => h.id === id) || { name: id }).name;
      const regionName = id => (REGIONS.find(r => r[0] === id) || [0, id])[1];
      const editing = list.find(x => x.id === rs.editingMuni) || null;
      const val = k => (editing ? editing[k] : "") || "";
      const rows = list.length ? list.map(x =>
        "<tr><td><strong>" + esc(x.name) + "</strong> / " + esc(x.uf) + "</td><td>" + esc(regionName(x.region)) + "</td>" +
        '<td><span class="mapa-cell-id">' + esc(x.hierarchy + x.population_band) + "</span> " + esc(hName(x.hierarchy)) + "</td>" +
        '<td class="mapa-num">' + (x.tax_exemption_limit_cents === null ? "Não configurado" : formatMoney(x.tax_exemption_limit_cents)) + "</td>" +
        "<td>" + esc(x.source || "—") + (x.date ? '<span class="mapa-sub">' + esc(formatDate(x.date)) + "</span>" : "") + "</td>" +
        '<td class="mapa-actions"><button type="button" class="btn btn-ghost btn-xs" data-action="muni-edit" data-id="' + x.id + '" aria-label="Editar ' + esc(x.name) + '">Editar</button>' +
        '<button type="button" class="btn btn-ghost btn-xs" data-action="muni-delete" data-id="' + x.id + '" aria-label="Excluir ' + esc(x.name) + '">Excluir</button></td></tr>'
      ).join("") : '<tr><td colspan="6" class="text-center">Nenhum município cadastrado.</td></tr>';
      const choose = [["", "Selecione…"]];
      box.innerHTML =
        '<details class="mapa-block mapa-rules-section" data-munis-details' + (rs.munisOpen || editing ? " open" : "") + ">" +
        '<summary class="mapa-block-head"><h3>Municípios <span class="mapa-count">' + list.length + "</span></h3>" +
        "<p>Salvos na hora; não entram nas versões de regras nem são apagados ao restaurar.</p></summary>" +
        '<div class="mapa-section-body">' +
        '<div class="table-wrap"><table class="data-table"><thead><tr><th scope="col">Município</th><th scope="col">Região</th>' +
        '<th scope="col">Célula</th><th scope="col">Limite de isenção</th><th scope="col">Fonte</th><th scope="col"><span class="visually-hidden">Ações</span></th></tr></thead>' +
        "<tbody>" + rows + "</tbody></table></div>" +
        '<details class="mapa-muni-new"' + (editing || rs.muniFormOpen ? " open" : "") + ' data-muni-form-details>' +
        '<summary class="btn btn-secondary btn-sm">' + (editing ? "Editando " + esc(editing.name) : "Novo município") + "</summary>" +
        '<form class="panel mapa-muni-form" data-muni-form>' +
          "<h4>" + (editing ? "Editar " + esc(editing.name) : "Novo município") + "</h4>" +
          '<div class="mapa-rules-grid">' +
            '<div class="form-group"><label for="mapa-mun-name">Nome</label><input id="mapa-mun-name" type="text" maxlength="120" required value="' + esc(val("name")) + '"></div>' +
            '<div class="form-group"><label for="mapa-mun-uf">UF</label><input id="mapa-mun-uf" type="text" maxlength="2" required pattern="[A-Za-z]{2}" value="' + esc(val("uf")) + '"></div>' +
            '<div class="form-group"><label for="mapa-mun-region">Região</label><select id="mapa-mun-region" required>' + optionsHtml(choose.concat(REGIONS), val("region")) + "</select></div>" +
            '<div class="form-group"><label for="mapa-mun-hierarchy">Hierarquia urbana</label><select id="mapa-mun-hierarchy" required>' +
              optionsHtml(choose.concat(m.hierarchies.map(h => [h.id, h.id + " · " + h.name])), val("hierarchy")) + "</select></div>" +
            '<div class="form-group"><label for="mapa-mun-band">Porte populacional</label><select id="mapa-mun-band" required>' +
              optionsHtml(choose.concat(m.population_bands.map(b => [b.id, b.id + " · " + b.name])), val("population_band")) + "</select></div>" +
            '<div class="form-group"><label for="mapa-mun-tax">Limite de isenção de impostos (R$)</label>' +
              '<input id="mapa-mun-tax" type="text" inputmode="decimal" autocomplete="off" placeholder="Vazio = não configurado" aria-describedby="mapa-mun-tax-hint" value="' +
              esc(editing && editing.tax_exemption_limit_cents !== null ? plainMoney.format(editing.tax_exemption_limit_cents / 100) : "") + '">' +
              '<span id="mapa-mun-tax-hint" class="mapa-hint">Ex.: 250.000,00</span></div>' +
            '<div class="form-group"><label for="mapa-mun-source">Fonte</label><input id="mapa-mun-source" type="text" maxlength="300" value="' + esc(val("source")) + '"></div>' +
            '<div class="form-group"><label for="mapa-mun-date">Data</label><input id="mapa-mun-date" type="date" value="' + esc(val("date")) + '"></div>' +
          "</div>" +
          '<div class="form-group"><label for="mapa-mun-notes">Notas</label><textarea id="mapa-mun-notes" rows="2">' + esc(val("notes")) + "</textarea></div>" +
          '<p class="mapa-hint">Hierarquia e porte vêm da classificação oficial do município; o app não os deduz da população.</p>' +
          '<div class="mapa-actions">' +
            (editing ? '<button type="button" class="btn btn-ghost btn-sm" data-action="muni-cancel">Cancelar edição</button>' : "") +
            '<button type="submit" class="btn btn-secondary btn-sm">' + (editing ? "Salvar município" : "Adicionar município") + "</button>" +
          "</div>" +
        "</form></details></div></details>";
    }

    async function refreshMunis() {
      const data = await requestJson(deps, "/api/mapa/municipalities");
      hooks.setMunicipalities(data.municipalities || []);
      renderMunis();
    }

    async function saveMuni(form) {
      const v = k => form.querySelector("#mapa-mun-" + k).value.trim();
      const taxInput = form.querySelector("#mapa-mun-tax");
      const tax = v("tax") ? parseMoneyInput(v("tax")) : null;
      const badTax = !!v("tax") && tax === null;
      taxInput.setAttribute("aria-invalid", badTax ? "true" : "false");
      form.querySelector("#mapa-mun-tax-hint").textContent = badTax ? "Valor inválido. Use o formato 250.000,00." : "Ex.: 250.000,00";
      if (badTax) { taxInput.focus(); return; }
      const body = {
        name: v("name"), uf: v("uf").toUpperCase(), region: v("region"), hierarchy: v("hierarchy"),
        population_band: v("band"), tax_exemption_limit_cents: tax, source: v("source"), date: v("date"), notes: v("notes"),
      };
      if (rs.editingMuni !== null) body.id = rs.editingMuni;
      try {
        await post("/api/mapa/municipalities/save", body);
        deps.toast("Município salvo.", "toast-success");
        rs.editingMuni = null;
        rs.muniFormOpen = false;
        await refreshMunis();
      } catch (err) {
        deps.toast("Mapa: " + err.message, "toast-error");
      }
    }

    async function deleteMuni(id) {
      const m = hooks.getMunicipalities().find(x => x.id === id);
      if (!m || !(await deps.confirmDialog("Excluir o município " + m.name + "? A Consulta que o usa volta à seleção manual.", "Excluir"))) return;
      try {
        await post("/api/mapa/municipalities/delete", { id });
        if (rs.editingMuni === id) rs.editingMuni = null;
        deps.toast("Município excluído.", "toast-success");
        await refreshMunis();
      } catch (err) {
        deps.toast("Mapa: " + err.message, "toast-error");
      }
    }

    // --- Histórico ---
    function renderHistory() {
      const box = $("[data-mapa-historico]");
      box.innerHTML =
        '<div class="mapa-block-head"><h3>Versões das regras</h3><p>Restaurar cria uma nova versão; nenhuma versão é apagada.</p></div>' +
        '<div class="table-wrap"><table class="data-table mapa-history-table"><thead><tr><th scope="col">Versão</th><th scope="col">Data</th>' +
        '<th scope="col">Nota</th><th scope="col"><span class="visually-hidden">Ações</span></th></tr></thead><tbody>' +
        rs.history.map(h => "<tr" + (h.version === rs.diffFor ? ' class="mapa-row-active"' : "") + ">" +
          '<td class="mapa-num">v' + h.version + (h.is_active ? ' <span class="mapa-tag">Ativa</span>' : "") + "</td>" +
          '<td class="mapa-num">' + esc(formatDateTime(h.created_at)) + "</td><td>" + esc(h.note || "—") + "</td>" +
          '<td class="mapa-actions">' + (h.is_active ? "" :
            '<button type="button" class="btn btn-ghost btn-xs" data-action="diff" data-version="' + h.version + '" aria-expanded="' + (h.version === rs.diffFor) + '">Ver diferenças</button>' +
            '<button type="button" class="btn btn-secondary btn-xs" data-action="restore-version" data-version="' + h.version + '">Restaurar esta versão</button>') +
          "</td></tr>").join("") +
        '</tbody></table></div><div class="mapa-history-detail" data-history-detail aria-live="polite"></div>';
    }

    async function showDiff(version) {
      rs.diffFor = rs.diffFor === version ? null : version;
      renderHistory();
      if (rs.diffFor === null) return;
      const box = $("[data-history-detail]");
      box.innerHTML = '<p class="mapa-empty">Carregando diferenças…</p>';
      const activeV = rs.active.version;
      try {
        const d = await requestJson(deps, "/api/mapa/diff?from=" + version + "&to=" + activeV);
        if (rs.diffFor !== version) return;
        box.innerHTML = "<h4>Diferenças entre a v" + version + " e a versão ativa</h4>" +
          diffTableHtml(d.diff, "v" + version, "Ativa (v" + activeV + ")");
      } catch (err) {
        if (rs.diffFor === version) box.innerHTML = '<p class="mapa-warning" role="alert">' + esc(err.message) + "</p>";
      }
    }

    async function restoreVersion(version) {
      const msg = "Restaurar a versão " + version + "? Será criada uma nova versão com essas regras; a atual continua no Histórico." +
        (isDirty() ? " As alterações não salvas no editor serão descartadas." : "");
      if (!(await deps.confirmDialog(msg, "Restaurar"))) return;
      const res = await mutate(() => post("/api/mapa/ruleset/restore-version", { version }), "Versão " + version + " restaurada.");
      if (!res.ok && res.err.issues) {
        $("[data-history-detail]").innerHTML = '<p class="mapa-warning" role="alert">A versão ' + version +
          " não pode ser restaurada: as regras dela não passam na validação atual.</p>" + issuesListHtml(res.err.issues);
      }
    }

    // --- Aviso de novo padrão (seed) ---
    async function refreshSeed() {
      try {
        rs.seed = (await requestJson(deps, "/api/mapa/seed-update")).update;
      } catch (err) {
        rs.seed = null;
      }
      renderSeed();
    }

    function renderSeed() {
      const box = $("[data-mapa-seed]");
      box.hidden = !rs.seed;
      box.innerHTML = !rs.seed ? "" :
        '<div class="mapa-seed" role="status"><p><strong>Novas regras padrão disponíveis</strong> · padrão v' + esc(rs.seed.seed_version) +
        " do app. Nada muda até você aplicar.</p>" +
        '<div class="mapa-actions"><button type="button" class="btn btn-ghost btn-sm" data-action="seed-diff" aria-expanded="' + rs.seedOpen + '">' +
        (rs.seedOpen ? "Ocultar mudanças" : "Ver mudanças") + "</button>" +
        '<button type="button" class="btn btn-secondary btn-sm" data-action="seed-apply">Aplicar</button></div></div>' +
        (rs.seedOpen ? diffTableHtml(rs.seed.diff, "Regras ativas", "Novo padrão") : "");
    }

    // --- Carga e eventos ---
    async function reload() {
      const [active, hist] = await Promise.all([
        requestJson(deps, "/api/mapa/ruleset"),
        requestJson(deps, "/api/mapa/history"),
      ]);
      rs.active = active;
      rs.draft = structuredClone(active.payload);
      rs.history = hist.history;
      rs.parseErrors = {};
      rs.issues = [];
      rs.diffFor = null;
      const panel = $("[data-mapa-regras]");
      if (!panel.querySelector("[data-rules-editor]")) {
        panel.innerHTML = '<div data-rules-editor class="mapa-rules"></div><section class="mapa-block" data-rules-munis></section>' +
          '<dialog class="mapa-dialog" data-save-dialog aria-labelledby="mapa-save-title"><form method="dialog" data-save-form>' +
            '<h3 id="mapa-save-title">Salvar nova versão</h3>' +
            "<p>A versão atual continua no Histórico e pode ser restaurada.</p>" +
            '<div class="form-group"><label for="mapa-save-note">Nota da versão</label>' +
              '<input id="mapa-save-note" type="text" maxlength="200" required pattern=".*\\S.*" autocomplete="off" aria-describedby="mapa-save-hint" placeholder="Ex.: taxa da Faixa 1 conforme nova circular">' +
              '<span id="mapa-save-hint" class="mapa-hint">Obrigatória, até 200 caracteres.</span></div>' +
            '<div class="modal-actions"><button type="button" class="btn btn-secondary btn-sm" data-action="save-cancel">Cancelar</button>' +
            '<button type="submit" class="btn btn-primary btn-sm">Salvar versão</button></div>' +
          "</form></dialog>";
      }
      renderEditor();
      renderMunis();
      renderHistory();
      validateNow();
    }

    function ensureLoaded() {
      if (!rs.loading) {
        rs.loading = reload().catch(err => {
          rs.loading = null;
          const html = '<div class="mapa-load-error" role="alert"><span>Não foi possível carregar as regras: ' + esc(err.message) +
            '</span><button type="button" class="btn btn-secondary btn-sm" data-action="reload">Tentar novamente</button></div>';
          $("[data-mapa-regras]").innerHTML = html;
          $("[data-mapa-historico]").innerHTML = html;
        });
      }
      return rs.loading;
    }

    const ACTIONS = {
      "reload": () => ensureLoaded(),
      "add-sub": b => addSub(b.dataset.group),
      "remove-sub": b => removeSub(b.dataset.id),
      "discard": () => discard(),
      "restore-default": () => restoreDefault(false),
      "save": () => openSave(),
      "save-cancel": b => b.closest("dialog").close(),
      "muni-edit": b => { rs.editingMuni = Number(b.dataset.id); renderMunis(); $("#mapa-mun-name").focus(); },
      "muni-cancel": () => { rs.editingMuni = null; renderMunis(); },
      "muni-delete": b => deleteMuni(Number(b.dataset.id)),
      "diff": b => showDiff(Number(b.dataset.version)),
      "restore-version": b => restoreVersion(Number(b.dataset.version)),
      "seed-diff": () => { rs.seedOpen = !rs.seedOpen; renderSeed(); },
      "seed-apply": () => restoreDefault(true),
    };

    function wire() {
      root.addEventListener("click", e => {
        const b = e.target.closest("[data-action]");
        if (b && !b.disabled && ACTIONS[b.dataset.action]) ACTIONS[b.dataset.action](b);
      });
      root.addEventListener("change", e => {
        if (e.target.matches("[data-rules-editor] [data-path]")) onFieldChange(e.target);
      });
      // "toggle" não borbulha: escuta na captura.
      root.addEventListener("toggle", e => {
        const d = e.target;
        if (!d.matches) return;
        if (d.matches("[data-rules-editor] details")) onToggle(d);
        else if (d.matches("[data-munis-details]")) rs.munisOpen = d.open;
        else if (d.matches("[data-muni-form-details]")) rs.muniFormOpen = d.open;
      }, true);
      root.addEventListener("submit", e => {
        if (e.target.matches("[data-muni-form]")) {
          e.preventDefault();
          saveMuni(e.target);
        } else if (e.target.matches("[data-save-form]")) {
          // Trata o submit direto (o evento "close" do <dialog> é assíncrono).
          e.preventDefault();
          e.target.closest("dialog").close();
          saveWithNote(e.target.querySelector("input").value.trim());
        }
      });
    }

    return { ensureLoaded, refreshSeed, wire };
  }

  window.AtlasMapa = {
    mount: mapaMount,
    _util: { formatMoney, formatRate, statusBadge, parseMoneyInput, maskMoney, esc, formatDate, requestJson, optionsHtml, REGIONS },
  };
})();
