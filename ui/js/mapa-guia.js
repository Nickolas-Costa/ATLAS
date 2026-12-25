/* ==========================================================================
   ATLAS — Mapa · Materiais (carregado na primeira abertura da aba Materiais)
   Registra window.AtlasMapa.templates e window.AtlasMapa.mountMateriais.
   A prévia e a impressão usam o mesmo DOM (.mapa-sheet, A4 paisagem em mm).
   ========================================================================== */
(function () {
  "use strict";

  const U = window.AtlasMapa._util;
  const esc = U.esc;
  const DISCLAIMER = "Material informativo. Não substitui simulação, análise de crédito ou as condições oficiais da CAIXA.";
  const REGION_NAMES = { nne: "Norte e Nordeste", demais: "Sul, Sudeste e Centro-Oeste" };
  const DEFAULT_OPTIONS = {
    title: "Guia de Financiamento Habitacional",
    subtitle: "Minha Casa, Minha Vida · Pró-Cotista · SBPE",
    blocks: { relacionamento: true, pro_cotista: true, faixa_inferior: true },
    region: "nne", cell: "D4", municipalityId: "", partner: true,
  };
  const BLOCK_LABELS = {
    relacionamento: "SBPE — relacionamento (Simples / Plus)",
    pro_cotista: "Pró-Cotista — requisitos",
    faixa_inferior: "Faixa inferior (subsídio, desconto cotista…)",
  };
  // Pendente ou status desconhecido nunca sai como confirmado.
  const MARK = '<sup class="gs-mark">*</sup>';
  const pend = status => (status === "confirmed" || status === "user" ? "" : MARK);
  const TBC = '<span class="gs-tbc">a confirmar</span>';

  function brandUrl(name, token) {
    return "/api/mapa/brand?name=" + encodeURIComponent(name) + "&token=" + encodeURIComponent(token || "");
  }

  function rate(bps, status) {
    return bps === null || bps === undefined ? TBC : esc(U.formatRate(bps)) + pend(status);
  }

  function waiting(effective) {
    return effective === "aguardando_regulamentacao" ? '<span class="gs-wait">aguardando regulamentação</span>' : "";
  }

  // 22500000 → "R$ 225 mil"; 225000000 → "R$ 2,25 mi"; valores quebrados ficam no formato completo.
  function shortMoney(cents) {
    if (cents === null || cents === undefined) return null;
    if (cents >= 100000000 && cents % 1000000 === 0) return "R$ " + (cents / 100000000).toLocaleString("pt-BR") + " mi";
    return cents % 100000 === 0 ? "R$ " + (cents / 100000).toLocaleString("pt-BR") + " mil" : U.formatMoney(cents);
  }

  const pct = bps => (bps === null || bps === undefined ? TBC : esc((bps / 100).toLocaleString("pt-BR")) + "%");
  const months = m => (m === null || m === undefined ? TBC : m % 12 === 0 ? m / 12 + " anos" : m + " meses");

  // "SFI (sem limite)": `unlimited` é regra informada; limite null sem `unlimited` é "a confirmar".
  function regimeLimit(r, name) {
    if (!r) return name + " " + TBC;
    const v = shortMoney(r.property_limit_cents);
    return (r.unlimited ? name + " (sem limite)" : v ? name + " até " + esc(v) : name + " " + TBC) + pend((r.meta || {}).status);
  }

  function incomeText(row) {
    const min = row.income_min_cents, max = row.income_max_cents;
    if (max === null || max === undefined) return "Acima de " + U.formatMoney(min);
    if (!min) return "Até " + U.formatMoney(max);
    return U.formatMoney(min) + " a " + U.formatMoney(max);
  }

  function program(snapshot, id) {
    return (snapshot.programs || []).find(p => p.id === id) || { meta: {} };
  }

  // ---------------- Template "guia-completo" ----------------
  function mainTable(snapshot, options) {
    const rows = snapshot.rows || [];
    const limitKey = r => [r.property_limit.cents, r.property_limit.label, r.property_limit.status].join("|");
    let html = "";
    rows.forEach((r, i) => {
      const prev = rows[i - 1], firstOfGroup = !prev || prev.group !== r.group;
      const groupSize = rows.filter(x => x.group === r.group).length;
      html += '<tr class="' + (firstOfGroup ? "gs-group-start" : "") + '">';
      if (firstOfGroup) html += '<th scope="rowgroup" rowspan="' + groupSize + '" class="gs-group">' + esc(r.group) + "</th>";
      html += '<td class="gs-income">' + esc(incomeText(r)) + "</td>";
      if (!prev || limitKey(prev) !== limitKey(r)) {
        let span = 1;
        while (rows[i + span] && limitKey(rows[i + span]) === limitKey(r)) span++;
        const pl = r.property_limit, value = shortMoney(pl.cents);
        html += '<td class="gs-limit" rowspan="' + span + '">' +
          (value ? '<span class="gs-limit-value">até ' + esc(value) + pend(pl.status) + "</span>" : TBC) +
          (pl.cell ? '<span class="gs-limit-label">' + esc(pl.label) + "</span>" : "") + "</td>";
      }
      html += '<td class="gs-rate">' + rate(r.rate.normal_bps, r.rate.status) + waiting(r.rate.effective_status) + "</td>";
      html += '<td class="gs-rate gs-rate-reduced">' +
        (r.cotista_eligible ? rate(r.rate.cotista_bps, r.rate.cotista_status) + waiting(r.rate.effective_status) : '<span class="gs-none">—</span>') + "</td>";
      html += "</tr>";
    });
    const pc = program(snapshot, "pro_cotista"), sbpe = program(snapshot, "sbpe");
    const progRow = (name, income, limitHtml, p) =>
      '<tr class="gs-group-start gs-program"><th scope="row" class="gs-group">' + esc(name) + "</th>" +
      '<td class="gs-income">' + income + "</td>" +
      '<td class="gs-limit">' + limitHtml + "</td>" +
      '<td class="gs-rate">' + rate(p.rate_bps, p.meta.status) + waiting(p.meta.effective_status) + "</td>" +
      '<td class="gs-rate gs-rate-reduced"><span class="gs-none">—</span></td></tr>';
    const pcLimit = shortMoney(pc.property_limit_cents);
    html += progRow("Pró-Cotista", "Cotista do FGTS" + pend(pc.meta.status),
      pcLimit ? '<span class="gs-limit-value">até ' + esc(pcLimit) + pend(pc.meta.status) + "</span>" : TBC, pc);
    const reg = sbpe.regimes;
    const sbpeLimit = shortMoney(sbpe.property_limit_cents);
    html += progRow("SBPE", "Sem limite de renda" + pend(sbpe.meta.status),
      reg ? '<span class="gs-limit-value">' + regimeLimit(reg.sfh, "SFH") + '</span><span class="gs-limit-label">acima: ' + regimeLimit(reg.sfi, "SFI") + "</span>"
        : sbpeLimit ? '<span class="gs-limit-value">até ' + esc(sbpeLimit) + pend(sbpe.meta.status) + "</span>" : TBC, sbpe);

    return '<table class="gs-table">' +
      "<colgroup><col class=\"gs-c-group\"><col class=\"gs-c-income\"><col class=\"gs-c-limit\"><col class=\"gs-c-rate\"><col class=\"gs-c-rate\"></colgroup>" +
      "<thead><tr>" +
        '<th scope="col" rowspan="2" class="gs-h-left">Modalidade</th>' +
        '<th scope="col" rowspan="2" class="gs-h-left">Enquadramento<small>renda familiar mensal</small></th>' +
        '<th scope="col" rowspan="2">Limite do imóvel</th>' +
        '<th scope="colgroup" colspan="2" class="gs-h-region">Taxas para ' + esc(REGION_NAMES[snapshot.region] || snapshot.region) + "<small>juros ao ano</small></th>" +
      "</tr><tr>" +
        '<th scope="col" class="gs-h-sub">Taxa normal</th>' +
        '<th scope="col" class="gs-h-sub gs-h-reduced">Taxa reduzida<small>cotista FGTS</small></th>' +
      "</tr></thead><tbody>" + html + "</tbody></table>";
  }

  function list(items) {
    return items && items.length ? "<ul>" + items.map(t => "<li>" + esc(t) + "</li>").join("") + "</ul>" : "<p>" + TBC + "</p>";
  }

  function sideColumn(snapshot, options) {
    let html = "";
    const sbpe = program(snapshot, "sbpe"), rel = sbpe.relationship || {};
    if (options.blocks.relacionamento) {
      html += '<section class="gs-card gs-block">' +
        "<h2>SBPE · taxas de relacionamento" + pend(sbpe.meta.status) + "</h2>" +
        '<h3><span class="gs-stem" aria-hidden="true"></span>Simples</h3>' + list(rel.simples) +
        '<h3><span class="gs-stem" aria-hidden="true"></span>Plus <small>relacionamento + renda</small></h3>' + list(rel.plus) +
        (rel.plus_one_of && rel.plus_one_of.length ? '<p class="gs-or">e ao menos um destes:</p>' + list(rel.plus_one_of) : "") +
        "</section>";
    }
    if (options.blocks.pro_cotista) {
      const pc = program(snapshot, "pro_cotista"), limit = shortMoney(pc.property_limit_cents);
      html += '<section class="gs-card gs-block">' +
        "<h2>Pró-Cotista" + pend(pc.meta.status) + "</h2>" +
        '<p class="gs-figures"><strong>' + rate(pc.rate_bps, pc.meta.status) + "</strong> ao ano · imóvel até " +
          (limit ? esc(limit) : TBC) + "</p>" + list(pc.requirements) + "</section>";
    }
    return html;
  }

  function strip(snapshot, options) {
    const sub = snapshot.subsidy || { meta: {} }, mcmv = program(snapshot, "mcmv"), pc = program(snapshot, "pro_cotista");
    const money = c => (c === null || c === undefined ? TBC : esc(U.formatMoney(c)));
    const noDiscount = Array.from(new Set((snapshot.rows || []).filter(r => !r.cotista_eligible).map(r => r.group)));
    const discount = mcmv.cotista_discount_bps === null || mcmv.cotista_discount_bps === undefined
      ? TBC : "−" + esc((mcmv.cotista_discount_bps / 100).toLocaleString("pt-BR")) + "\u00a0p.p.";
    // Textos de regra vêm do conjunto de regras (notas), não do template.
    const others = (snapshot.programs || []).filter(p => p.id !== "mcmv").map(p => p.name);
    const reqs = pc.requirements || [];
    const pcLimit = shortMoney(pc.property_limit_cents);
    const item = (title, body) => '<div class="gs-strip-item"><h3><span class="gs-stem" aria-hidden="true"></span>' + title + "</h3><p>" + body + "</p></div>";
    return '<div class="gs-strip gs-block">' +
      item("Subsídio" + pend(sub.meta.status),
        "Referência para renda familiar de até " + money(sub.income_limit_cents) + "; sem dependentes, até " +
        money(sub.single_person_limit_cents) + "." + (sub.guaranteed ? "" : " Sujeito às condições do programa — não é garantido.")) +
      item("Desconto cotista FGTS\u00a0" + discount + pend(mcmv.meta.status),
        mcmv.meta.notes ? esc(mcmv.meta.notes)
          : "Redução na taxa para cotistas do FGTS." + (noDiscount.length ? " Não se aplica à " + esc(noDiscount.join(" e ")) + "." : "")) +
      item("Sem subsídio" + pend(sub.meta.status),
        "Renda familiar acima de " + money(sub.income_limit_cents) + (others.length ? " e as modalidades " + esc(others.join(" e ")) : "") + ".") +
      item("Pró-Cotista" + pend(pc.meta.status),
        options.blocks.pro_cotista
          ? "Taxa de " + rate(pc.rate_bps, pc.meta.status) + " ao ano para imóvel de até " + (pcLimit ? esc(pcLimit) : TBC) + ". Requisitos no quadro ao lado."
          : reqs.length ? esc(reqs.join("; ")) + "." : TBC) +
      sbpeItem(program(snapshot, "sbpe").regimes, item) +
      "</div>";
  }

  function sbpeItem(reg, item) {
    if (!reg) return "";
    const sfh = reg.sfh || { meta: {} }, sfi = reg.sfi || { meta: {} }, mark = pend(sfh.meta.status);
    const fgts = ["sfh", "sfi"].map(k => reg[k] && reg[k].fgts_allowed);
    const fgtsText = fgts.some(v => v === null || v === undefined) ? "FGTS: " + TBC
      : fgts[0] && !fgts[1] ? "FGTS só no SFH" : fgts[0] ? "FGTS no SFH e no SFI" : fgts[1] ? "FGTS só no SFI" : "Sem uso do FGTS";
    return item("SBPE · SFH e SFI",
      regimeLimit(reg.sfh, "SFH") + ": custo efetivo até " + pct(sfh.max_cet_bps) + mark + " a.a., prazo até " +
      months(sfh.max_term_months) + mark + ", parcela até " + pct(sfh.max_income_commitment_bps) + mark + " da renda, cota até " +
      pct(sfh.max_ltv_bps) + mark + ". " + fgtsText + ". Acima: " + regimeLimit(reg.sfi, "SFI") + ".");
  }

  function footer(snapshot, options, sheetHtml) {
    const updated = snapshot.updated_at ? U.formatDate(snapshot.updated_at) : "data não informada";
    const m = snapshot.municipality;
    const place = (m ? "Município: " + esc(m.name + (m.uf ? " / " + m.uf : "")) + " · " : "") +
      "Limite Faixas 1 e 2: " + esc(snapshot.cell_label || snapshot.cell);
    const tax = snapshot.tax_exemption || {};
    const taxText = tax.cents !== null && tax.cents !== undefined
      ? "Isenção de impostos no município: imóveis até " + esc(U.formatMoney(tax.cents)) + (tax.source ? " (" + esc(tax.source) + ")" : "") + "."
      : esc(tax.message || "Consulte a legislação municipal sobre isenção de impostos.");
    const legend = [];
    if (sheetHtml.indexOf('class="gs-mark"') >= 0 || sheetHtml.indexOf('class="gs-tbc"') >= 0) {
      legend.push("<span><sup class=\"gs-mark\">*</sup> a confirmar: condição ainda sem confirmação em fonte oficial — confira antes de contratar.</span>");
    }
    if (sheetHtml.indexOf('class="gs-wait"') >= 0) {
      legend.push("<span>aguardando regulamentação: condição aprovada que ainda depende de regulamentação para valer.</span>");
    }
    return '<footer class="gs-foot">' +
      '<div class="gs-foot-info"><p><strong>Regras atualizadas em ' + esc(updated) + "</strong> · " + place + "</p>" +
        "<p>" + taxText + "</p>" + (legend.length ? '<p class="gs-legend">' + legend.join("") + "</p>" : "") + "</div>" +
      '<p class="gs-disclaimer">' + esc(DISCLAIMER) + "</p></footer>";
  }

  // Grafismo geométrico próprio (losango azul sobre divisas laranja), aplicado só em faixas diagonais;
  // inspirado na linguagem da marca sem reproduzir logo nem padronagem oficial.
  const PATTERN = (id) =>
    '<defs><pattern id="' + id + '" width="8" height="8" patternUnits="userSpaceOnUse">' +
      '<rect width="8" height="8" fill="#001364"/>' +
      '<polyline points="0,8 4,4 8,8" fill="none" stroke="#FF8A16" stroke-width="1.1"/>' +
      '<polygon points="4,0.6 6.6,3.2 4,5.8 1.4,3.2" fill="#0033FF"/>' +
    "</pattern></defs>";
  const CORNER_SVG =
    '<svg class="gs-corner" viewBox="0 0 62 30" preserveAspectRatio="xMaxYMin meet" aria-hidden="true">' +
      PATTERN("gs-pat-c") +
      '<polygon points="30,0 40,0 16,24 6,24" fill="#FF8A16"/>' +
      '<polygon points="43,0 62,0 62,6 38,30 19,30" fill="url(#gs-pat-c)"/>' +
    "</svg>";
  const BASE_SVG =
    '<svg class="gs-base-stems" viewBox="0 0 60 40" preserveAspectRatio="xMaxYMax meet" aria-hidden="true">' +
      PATTERN("gs-pat-b") +
      '<polygon points="60,4 60,16 36,40 24,40" fill="#FF8A16"/>' +
      '<polygon points="60,20 60,40 40,40" fill="url(#gs-pat-b)"/>' +
    "</svg>";

  function renderGuia(snapshot, options, brand) {
    const o = Object.assign({}, DEFAULT_OPTIONS, options || {});
    o.blocks = Object.assign({}, DEFAULT_OPTIONS.blocks, (options || {}).blocks);
    brand = brand || {};
    const side = sideColumn(snapshot, o);
    const logo = (name, cls, alt) => name
      ? '<img class="' + cls + '" src="' + esc(brandUrl(name, brand.token)) + '" alt="' + esc(alt) + '">' : "";
    let body =
      '<header class="gs-head">' +
        (brand.caixa_logo ? '<div class="gs-logo-box">' + logo(brand.caixa_logo, "gs-logo", "CAIXA") + "</div>" : "") +
        '<div class="gs-titles"><h1>' + esc(o.title) + "</h1>" + (o.subtitle ? "<p>" + esc(o.subtitle) + "</p>" : "") + "</div>" +
        (o.partner && brand.partner_logo ? '<div class="gs-partner">' + logo(brand.partner_logo, "gs-partner-logo", "Marca parceira") + "</div>" : "") +
        CORNER_SVG +
      "</header>" +
      '<main class="gs-body' + (side ? "" : " gs-body-single") + '">' +
        '<div class="gs-main gs-block">' + mainTable(snapshot, o) + "</div>" +
        (side ? '<aside class="gs-side">' + side + "</aside>" : "") +
      "</main>";
    const bottom = (o.blocks.faixa_inferior ? strip(snapshot, o) : "");
    body += '<div class="gs-base">' + bottom + footer(snapshot, o, body + bottom) + BASE_SVG + "</div>";
    const sheet = document.createElement("article");
    sheet.className = "mapa-sheet";
    sheet.setAttribute("aria-label", "Prévia do material: " + o.title);
    sheet.innerHTML = body;
    return sheet;
  }

  const TEMPLATES = window.AtlasMapa.templates = window.AtlasMapa.templates || {};
  TEMPLATES["guia-completo"] = {
    name: "Guia completo (A4 paisagem)",
    blocks: ["relacionamento", "pro_cotista", "faixa_inferior"],
    render: renderGuia,
  };

  // ---------------- Editor, prévia e impressão ----------------
  function mountMateriais(root, deps, ctx) {
    const st = {
      materials: [], materialId: null, name: "Guia completo", template: "guia-completo",
      options: JSON.parse(JSON.stringify(DEFAULT_OPTIONS)),
      snapshot: null, snapshotError: null, brand: null, seq: 0, loaded: false,
    };
    const $ = sel => root.querySelector(sel);
    const call = (url, body) => U.requestJson(deps, url, body === undefined ? undefined : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });

    root.innerHTML =
      '<div class="mapa-materiais">' +
        '<form class="panel mapa-form mg-form" novalidate>' +
          "<h3>Material</h3>" +
          '<div class="form-group"><label for="mg-material">Materiais salvos</label><select id="mg-material"></select></div>' +
          '<div class="form-group"><label for="mg-name">Nome do material</label><input id="mg-name" type="text" maxlength="80" autocomplete="off" aria-describedby="mg-name-hint">' +
            '<span id="mg-name-hint" class="mapa-hint">Letras, números, espaços e . , ( ) -</span></div>' +
          '<div class="form-group"><label for="mg-template">Modelo</label><select id="mg-template"></select></div>' +
          '<div class="form-group"><label for="mg-title">Título</label><input id="mg-title" type="text" maxlength="90" autocomplete="off"></div>' +
          '<div class="form-group"><label for="mg-subtitle">Subtítulo</label><input id="mg-subtitle" type="text" maxlength="120" autocomplete="off"></div>' +
          '<fieldset class="mg-fieldset"><legend>Blocos</legend><div data-mg-blocks></div></fieldset>' +
          '<div class="form-group"><label for="mg-region">Região das taxas</label><select id="mg-region"></select></div>' +
          '<div class="form-group"><label for="mg-municipality">Município salvo</label><select id="mg-municipality"></select></div>' +
          '<div class="form-row">' +
            '<div class="form-group"><label for="mg-hierarchy">Hierarquia urbana</label><select id="mg-hierarchy"></select></div>' +
            '<div class="form-group"><label for="mg-band">Porte populacional</label><select id="mg-band"></select></div>' +
          "</div>" +
          '<label class="mapa-check"><input type="checkbox" id="mg-partner"> <span>Exibir marca parceira</span></label>' +
          '<span class="mapa-hint" data-mg-partner-hint hidden>Arquivo parceiro-logo.svg ou .png não encontrado na pasta da marca; o guia sai sem ele.</span>' +
          '<div class="mg-actions">' +
            '<button type="submit" class="btn btn-primary btn-sm">Salvar material</button>' +
            '<button type="button" class="btn btn-secondary btn-sm" data-mg="delete">Excluir</button>' +
          "</div>" +
        "</form>" +
        '<section class="mg-preview" aria-label="Prévia do material">' +
          '<div class="mg-toolbar"><p class="mapa-hint">Prévia em escala — a impressão sai em uma página A4 paisagem.</p>' +
            '<button type="button" class="btn btn-primary btn-sm" data-mg="print">Imprimir / Salvar PDF</button></div>' +
          '<div data-mg-notices></div>' +
          '<div class="mg-stage-wrap"><button type="button" class="icon-btn mg-expand" data-mg="expand" aria-pressed="false" aria-label="Expandir prévia" title="Expandir prévia">' +
            '<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5h3.5V6M6 13.5H2.5V10M13.5 2.5 9 7M2.5 13.5 7 9"/></svg></button><div class="mg-stage" data-mg-stage></div></div>' +
        "</section>" +
      "</div>";

    const f = {
      material: $("#mg-material"), name: $("#mg-name"), template: $("#mg-template"), title: $("#mg-title"),
      subtitle: $("#mg-subtitle"), region: $("#mg-region"), muni: $("#mg-municipality"),
      hierarchy: $("#mg-hierarchy"), band: $("#mg-band"), partner: $("#mg-partner"),
    };
    const stage = $("[data-mg-stage]");

    f.template.innerHTML = U.optionsHtml(Object.keys(TEMPLATES).map(id => [id, TEMPLATES[id].name]), st.template);
    f.region.innerHTML = U.optionsHtml(U.REGIONS, st.options.region);
    const matrix = ctx.matrix();
    f.hierarchy.innerHTML = U.optionsHtml(matrix.hierarchies.map(h => [h.id, h.id + " · " + h.name]), "");
    f.band.innerHTML = U.optionsHtml(matrix.population_bands.map(b => [b.id, b.id + " · " + b.name]), "");

    function currentMunicipality() {
      return ctx.getMunicipalities().find(m => String(m.id) === String(st.options.municipalityId)) || null;
    }

    function fillForm() {
      const o = st.options;
      f.material.innerHTML = U.optionsHtml([["", "Novo material"]].concat(st.materials.map(m => [String(m.id), m.name])),
        st.materialId === null ? "" : String(st.materialId));
      f.name.value = st.name;
      f.template.value = TEMPLATES[st.template] ? st.template : "guia-completo";
      f.title.value = o.title;
      f.subtitle.value = o.subtitle;
      const tpl = TEMPLATES[f.template.value];
      $("[data-mg-blocks]").innerHTML = tpl.blocks.map(id =>
        '<label class="mapa-check"><input type="checkbox" data-mg-block="' + esc(id) + '"' + (o.blocks[id] !== false ? " checked" : "") +
        "> <span>" + esc(BLOCK_LABELS[id] || id) + "</span></label>").join("");
      f.partner.checked = o.partner !== false;
      root.querySelector('[data-mg="delete"]').disabled = st.materialId === null;
      fillLocation();
    }

    function fillLocation() {
      const o = st.options, munis = ctx.getMunicipalities();
      if (o.municipalityId && !currentMunicipality()) o.municipalityId = "";
      f.muni.innerHTML = U.optionsHtml([["", "Nenhum — escolher hierarquia e porte"]].concat(
        munis.map(m => [String(m.id), m.name + (m.uf ? " / " + m.uf : "")])), String(o.municipalityId || ""));
      f.muni.disabled = !munis.length;
      const m = currentMunicipality();
      if (m) { o.region = m.region; o.cell = m.hierarchy + m.population_band; }
      f.region.value = o.region;
      f.hierarchy.value = o.cell.charAt(0);
      f.band.value = o.cell.slice(1);
      [f.region, f.hierarchy, f.band].forEach(el => { el.disabled = !!m; });
    }

    function renderNotices() {
      const b = st.brand, box = $("[data-mg-notices]");
      let html = "";
      if (b && !b.caixa_logo) {
        html += '<div class="mg-notice" role="status"><div><strong>Logo da CAIXA não encontrado.</strong> ' +
          "O guia será impresso sem logo. Coloque o arquivo oficial na pasta da marca com um destes nomes: " +
          "<code>caixa-logo.svg</code> ou <code>caixa-logo.png</code> (versão positiva, para fundo branco). " +
          "Opcionais: <code>parceiro-logo.svg|png</code> e fontes Caixa Display/Text em <code>.woff2</code>, <code>.ttf</code> ou <code>.otf</code>. Use nomes em minúsculas, sem espaços (ex.: <code>caixa-display-bold.ttf</code>).</div>" +
          '<div class="mg-notice-actions"><button type="button" class="btn btn-secondary btn-sm" data-mg="open-folder">Abrir pasta da marca</button>' +
          '<button type="button" class="btn btn-ghost btn-sm" data-mg="recheck">Verificar novamente</button></div></div>';
      }
      if (st.snapshotError) {
        html += '<div class="mapa-load-error" role="alert"><span>Não foi possível atualizar a prévia: ' + esc(st.snapshotError) +
          '</span><button type="button" class="btn btn-secondary btn-sm" data-mg="retry">Tentar novamente</button></div>';
      }
      if (st.overflow) {
        html += '<div class="mapa-load-error" role="alert"><span>O conteúdo não cabe na folha. Oculte um bloco ou encurte o título.</span></div>';
      }
      box.innerHTML = html;
      $("[data-mg-partner-hint]").hidden = !(b && st.options.partner && !b.partner_logo);
    }

    function injectFonts(fonts) {
      let style = document.getElementById("mapa-guia-fonts");
      if (!style) {
        style = document.createElement("style");
        style.id = "mapa-guia-fonts";
        document.head.appendChild(style);
      }
      const FORMATS = { woff2: "woff2", ttf: "truetype", otf: "opentype" };
      const WEIGHTS = [["extrabold", 800], ["semibold", 600], ["bold", 700], ["medium", 500], ["light", 300], ["black", 900]];
      style.textContent = (fonts || []).map(name => {
        const family = /display/.test(name) ? "Caixa Display" : /text/.test(name) ? "Caixa Text" : null;
        if (!family) return "";
        const w = (WEIGHTS.find(([k]) => name.indexOf(k) >= 0) || [null, 400])[1];
        return '@font-face{font-family:"' + family + '";src:url("' + brandUrl(name, deps.atlasToken) + '") format("' +
          FORMATS[name.split(".").pop()] + '");font-weight:' + w + ";font-style:" + (/italic/.test(name) ? "italic" : "normal") + ";font-display:block}";
      }).join("\n");
    }

    async function refreshBrand() {
      try {
        st.brand = await call("/api/mapa/brand-status");
      } catch (err) {
        st.brand = { caixa_logo: null, partner_logo: null, fonts: [] };
      }
      injectFonts(st.brand.fonts);
    }

    const preview = $(".mg-preview");
    const stageWrap = $(".mg-stage-wrap");
    function fit() {
      const sheet = stage.querySelector(".mapa-sheet");
      if (!sheet) { stage.style.height = ""; stage.style.width = ""; return; }
      const expanded = preview.classList.contains("mg-preview-expanded");
      // Expandida: cabe na largura e na altura da área (até 2x); normal: só reduz para caber na coluna.
      const scale = expanded
        ? Math.min(2, stageWrap.clientWidth / sheet.offsetWidth, stageWrap.clientHeight / sheet.offsetHeight)
        : Math.min(1, stageWrap.clientWidth / sheet.offsetWidth);
      sheet.style.transform = "scale(" + scale + ")";
      stage.style.width = expanded ? sheet.offsetWidth * scale + "px" : "";
      stage.style.height = sheet.offsetHeight * scale + "px";
    }

    // Expandida, a prévia é modal: o resto da tela fica inerte (sem foco, clique nem leitor de tela).
    // Avisos e diálogos do app ficam de fora para continuar visíveis e utilizáveis.
    let inerted = [];
    function setBackgroundInert(on) {
      inerted.forEach(el => { el.inert = false; });
      inerted = [];
      if (!on) return;
      for (let el = preview; el !== document.body; el = el.parentElement) {
        for (const sib of el.parentElement.children) {
          if (sib === el || sib.inert || sib.matches("script, .toast-stack, .modal-overlay, .drop-overlay")) continue;
          sib.inert = true;
          inerted.push(sib);
        }
      }
    }

    function setExpanded(on) {
      const b = $('[data-mg="expand"]');
      const label = () => {
        b.setAttribute("aria-pressed", String(on));
        b.setAttribute("aria-label", on ? "Reduzir prévia" : "Expandir prévia");
        b.title = on ? "Reduzir prévia (Esc)" : "Expandir prévia";
      };
      const anim = deps.motion || (() => Promise.resolve());
      if (on) {
        preview.classList.add("mg-preview-expanded");
        setBackgroundInert(true);
        label();
        fit();
        b.focus();
        anim(preview, [{ opacity: 0, transform: "scale(0.97)" }, { opacity: 1, transform: "none" }], 240);
      } else {
        setBackgroundInert(false);
        anim(preview, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "scale(0.98)" }], 160,
          "cubic-bezier(0.4, 0, 1, 1)").then(() => {
          preview.classList.remove("mg-preview-expanded");
          label();
          fit();
        });
      }
    }
    document.addEventListener("keydown", e => {
      if (!preview.classList.contains("mg-preview-expanded")) return;
      if (e.key === "Escape") return setExpanded(false);
      if (e.key !== "Tab") return;
      // O Tab circula só pelos botões da prévia (sem isso, ia para o corpo da página atrás do fundo escuro).
      const items = Array.from(preview.querySelectorAll("button:not(:disabled)")).filter(x => x.offsetParent);
      const edge = e.shiftKey ? items[0] : items[items.length - 1];
      if (!items.includes(document.activeElement) || document.activeElement === edge) {
        e.preventDefault();
        (e.shiftKey ? items[items.length - 1] : items[0]).focus();
      }
    });
    // Clique no fundo escurecido (fora da prévia) também reduz.
    document.addEventListener("click", e => {
      if (preview.classList.contains("mg-preview-expanded") && !preview.contains(e.target) &&
        !e.target.closest(".toast-stack, .modal-overlay")) setExpanded(false);
    });

    function render() {
      if (!st.snapshot) { stage.innerHTML = ""; fit(); renderNotices(); return; }
      const snap = Object.assign({}, st.snapshot, { municipality: st.snapshotMunicipality });
      const sheet = TEMPLATES[st.template].render(snap, st.options, Object.assign({ token: deps.atlasToken }, st.brand));
      stage.replaceChildren(sheet);
      const body = sheet.querySelector(".gs-body");
      st.overflow = !!body && body.scrollHeight > body.clientHeight + 1;
      fit();
      renderNotices();
    }

    async function refreshSnapshot() {
      const seq = ++st.seq, o = st.options, muni = currentMunicipality();
      const params = new URLSearchParams({ region: o.region, cell: o.cell });
      if (o.municipalityId) params.set("municipality_id", o.municipalityId);
      try {
        const snap = await call("/api/mapa/snapshot?" + params.toString());
        if (seq !== st.seq) return;
        st.snapshot = snap;
        st.snapshotMunicipality = muni;
        st.snapshotError = null;
      } catch (err) {
        if (seq !== st.seq) return;
        // Nunca imprimir regras antigas ao lado de um erro.
        st.snapshot = null;
        st.snapshotError = err.message;
      }
      render();
    }

    async function refreshMaterials() {
      try {
        st.materials = (await call("/api/mapa/materials")).materials || [];
      } catch (err) {
        deps.toast("Materiais: " + err.message, "toast-error");
      }
    }

    function loadMaterial(id) {
      const m = st.materials.find(x => String(x.id) === String(id));
      if (!m) {
        st.materialId = null;
        st.name = "Guia completo";
        st.template = "guia-completo";
        st.options = JSON.parse(JSON.stringify(DEFAULT_OPTIONS));
      } else {
        st.materialId = m.id;
        st.name = m.name;
        st.template = TEMPLATES[m.template] ? m.template : "guia-completo";
        const o = m.options || {};
        st.options = Object.assign(JSON.parse(JSON.stringify(DEFAULT_OPTIONS)), o, {
          blocks: Object.assign({}, DEFAULT_OPTIONS.blocks, o.blocks),
          municipalityId: o.municipalityId ? String(o.municipalityId) : "",
        });
      }
      fillForm();
      refreshSnapshot();
    }

    async function save() {
      const name = f.name.value.trim();
      if (!name) {
        f.name.setAttribute("aria-invalid", "true");
        f.name.focus();
        deps.toast("Dê um nome ao material.", "toast-error");
        return;
      }
      f.name.removeAttribute("aria-invalid");
      try {
        const saved = await call("/api/mapa/materials/save",
          { id: st.materialId, template: st.template, name, options: st.options });
        await refreshMaterials();
        st.materialId = saved.id;
        st.name = saved.name;
        fillForm();
        deps.toast("Material salvo.", "toast-success");
      } catch (err) {
        deps.toast("Não foi possível salvar: " + err.message, "toast-error");
      }
    }

    async function remove() {
      const m = st.materials.find(x => x.id === st.materialId);
      if (!m || !(await deps.confirmDialog("Excluir o material " + m.name + "?", "Excluir"))) return;
      try {
        await call("/api/mapa/materials/delete", { id: m.id });
        await refreshMaterials();
        loadMaterial(null);
        deps.toast("Material excluído.", "toast-success");
      } catch (err) {
        deps.toast("Não foi possível excluir: " + err.message, "toast-error");
      }
    }

    // Move a própria folha para um host direto do <body> durante a impressão
    // (o CSS de impressão esconde o resto) e devolve no afterprint.
    function printSheet() {
      const sheet = stage.querySelector(".mapa-sheet");
      if (!sheet) { deps.toast("Prévia indisponível para impressão.", "toast-error"); return; }
      const host = document.createElement("div");
      host.className = "mapa-print-host";
      host.appendChild(sheet);
      document.body.appendChild(host);
      document.documentElement.classList.add("mapa-printing");
      // Idempotente: roda no afterprint e logo após window.print() retornar (WebView2).
      const restore = () => {
        window.removeEventListener("afterprint", restore);
        document.documentElement.classList.remove("mapa-printing");
        if (sheet.parentNode === host && !stage.querySelector(".mapa-sheet")) stage.replaceChildren(sheet);
        host.remove();
        fit();
      };
      window.addEventListener("afterprint", restore);
      window.print();
      restore();
    }

    const ACTIONS = {
      "delete": remove,
      "print": printSheet,
      "expand": () => setExpanded(!preview.classList.contains("mg-preview-expanded")),
      "retry": refreshSnapshot,
      "recheck": () => refreshBrand().then(render),
      "open-folder": () => call("/api/mapa/brand/open-folder", {})
        .catch(err => deps.toast("Pasta da marca: " + err.message, "toast-error")),
    };
    root.addEventListener("click", e => {
      const b = e.target.closest("[data-mg]");
      if (b && !b.disabled && ACTIONS[b.dataset.mg]) ACTIONS[b.dataset.mg]();
    });
    $(".mg-form").addEventListener("submit", e => { e.preventDefault(); save(); });
    f.material.addEventListener("change", () => loadMaterial(f.material.value));
    f.name.addEventListener("input", () => { st.name = f.name.value; });
    f.template.addEventListener("change", () => { st.template = f.template.value; fillForm(); render(); });
    f.title.addEventListener("input", () => { st.options.title = f.title.value; render(); });
    f.subtitle.addEventListener("input", () => { st.options.subtitle = f.subtitle.value; render(); });
    f.partner.addEventListener("change", () => { st.options.partner = f.partner.checked; render(); });
    $("[data-mg-blocks]").addEventListener("change", e => {
      const id = e.target.dataset.mgBlock;
      if (id) { st.options.blocks[id] = e.target.checked; render(); }
    });
    const onLocation = () => {
      st.options.municipalityId = f.muni.value;
      if (!currentMunicipality()) {
        st.options.region = f.region.value;
        st.options.cell = f.hierarchy.value + f.band.value;
      }
      fillLocation();
      refreshSnapshot();
    };
    [f.muni, f.region, f.hierarchy, f.band].forEach(el => el.addEventListener("change", onLocation));
    if (window.ResizeObserver) new ResizeObserver(fit).observe(stageWrap);

    // Chamado a cada abertura da aba: regras, municípios e marca podem ter mudado.
    async function onShow() {
      if (!st.loaded) {
        st.loaded = true;
        await Promise.all([refreshMaterials(), refreshBrand()]);
        fillForm();
      } else {
        await refreshBrand();
        fillLocation();
      }
      await refreshSnapshot();
    }

    return { onShow };
  }

  window.AtlasMapa.mountMateriais = mountMateriais;
})();
