/* Atlas · Biblioteca: fila de envio (vários arquivos, cada um com seus dados), nova versão de um
 * documento existente e leitor do documento. Usa de app.js: apiFetch, toast, confirmDialog,
 * fileToBase64, loadCatalog, catalogDocs, pendingUploadFile, MAX_UPLOAD_MB, escapeHtml,
 * getDocumentFileUrl, promptConvertDocument. */
"use strict";

// --- Fila de envio -----------------------------------------------------------
// O servidor processa um documento por vez (INGEST_LOCK, por causa da memória): a fila
// envia em sequência, sozinha, e cada item guarda seus próprios dados e resultado.
const upload = { mode: "new", items: [], index: 0, running: false, jobId: null, stop: false };
const FIELD_IDS = {
  friendly_name: "up-friendly-name", code: "up-code", version_label: "up-version-label",
  effective_date: "up-effective-date", notes: "up-notes", keywords: "up-keywords", content: "up-content",
};
const STATUS_TEXT = { pending: "Na fila", processing: "Processando", done: "Pronto", error: "Erro", cancelled: "Cancelado" };
const $id = id => document.getElementById(id);

function fieldsFromFilename(filename) {
  const base = filename.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim();
  return { friendly_name: base, code: base.toUpperCase().replace(/ /g, "_"), version_label: "", effective_date: "", notes: "", keywords: "", content: "" };
}

function effectiveCode(f) {
  return (f.code || f.friendly_name.toUpperCase().replace(/ /g, "_")).toUpperCase();
}

// Mesma regra do servidor: categoria (ou código) igual substitui a versão vigente.
function existingFor(f) {
  if (!f.friendly_name) return null;
  return catalogDocs.find(d => (d.friendly_name || "").toUpperCase() === f.friendly_name.toUpperCase())
    || catalogDocs.find(d => (d.code || "").toUpperCase() === effectiveCode(f)) || null;
}

function currentItem() { return upload.items[upload.index] || null; }

function saveFields() {
  const item = currentItem();
  if (!item || item.status === "done" || item.status === "processing") return;
  Object.entries(FIELD_IDS).forEach(([key, id]) => { item.fields[key] = $id(id).value.trim(); });
}

function addFiles(files) {
  const list = [...files];
  if (!list.length) return;
  if (upload.mode === "replace") {
    upload.items = [];
    list.length = 1;
  }
  list.forEach(file => {
    const fields = fieldsFromFilename(file.name);
    if (upload.mode === "replace") Object.assign(fields, replaceTargetFields());
    const tooBig = file.size > MAX_UPLOAD_MB * 1024 * 1024;
    upload.items.push({
      file, isText: false, fields,
      status: tooBig ? "error" : "pending",
      message: tooBig ? `Arquivo com ${(file.size / 1048576).toFixed(1)} MB: o limite é ${MAX_UPLOAD_MB} MB. Divida o pacote em partes menores.` : "",
      percent: 0, result: null,
    });
  });
  upload.index = upload.items.length - list.length;
  renderUpload();
  $id("up-friendly-name").focus();
}

function addTextItem() {
  saveFields();
  const fields = fieldsFromFilename("");
  if (upload.mode === "replace") { upload.items = []; Object.assign(fields, replaceTargetFields()); }
  upload.items.push({ file: null, isText: true, fields, status: "pending", message: "", percent: 0, result: null });
  upload.index = upload.items.length - 1;
  renderUpload();
  $id(upload.mode === "replace" ? "up-content" : "up-friendly-name").focus();
}

function replaceTargetFields() {
  const doc = catalogDocs.find(d => d.code === $id("up-replace-select").value);
  return doc ? { friendly_name: doc.friendly_name, code: doc.code } : {};
}

function setUploadMode(mode, code) {
  saveFields();
  upload.mode = mode;
  document.querySelectorAll("[data-upload-mode]").forEach(b => b.setAttribute("aria-checked", String(b.dataset.uploadMode === mode)));
  const select = $id("up-replace-select");
  if (mode === "replace") {
    select.innerHTML = catalogDocs.map(d =>
      `<option value="${escapeHtml(d.code)}">${escapeHtml(d.friendly_name)} [${escapeHtml(d.code)}] · ${escapeHtml(d.version_label || "")}</option>`).join("");
    if (code) select.value = code;
    upload.items = upload.items.slice(0, 1);
    upload.index = 0;
    upload.items.forEach(item => Object.assign(item.fields, replaceTargetFields()));
  }
  $id("up-file-input").multiple = mode !== "replace";
  $id("upload-mode-desc").textContent = mode === "replace"
    ? "Escolha o documento e o arquivo da nova versão. A versão vigente vai para o histórico."
    : "Cada arquivo vira um documento com seus próprios dados. Uma categoria igual a outra já existente substitui a versão vigente.";
  renderUpload();
}

function resetUpload() {
  upload.items = [];
  upload.index = 0;
  upload.running = false;
  upload.jobId = null;
  upload.stop = false;
  pendingUploadFile = null;
  $id("up-file-input").value = "";
  renderUpload();
}

function renderUpload() {
  const items = upload.items;
  const item = currentItem();
  const replace = upload.mode === "replace";
  $id("up-replace-group").classList.toggle("hidden", !replace || !catalogDocs.length);
  if (replace) {
    const doc = catalogDocs.find(d => d.code === $id("up-replace-select").value);
    $id("up-replace-hint").textContent = doc
      ? `Vigente hoje: ${doc.version_label || "sem rótulo"}${doc.effective_date ? " · vigência " + window.AtlasDate.isoToBr(doc.effective_date) : ""}.`
      : "Nenhum documento na biblioteca ainda.";
  }
  const zone = $id("upload-dropzone");
  zone.classList.toggle("has-file", items.length > 0);
  $id("upload-dropzone-label").textContent = replace
    ? (items.length ? "Trocar o arquivo da nova versão" : "Escolha o arquivo da nova versão")
    : (items.length ? "Adicionar mais arquivos" : "Escolha os arquivos ou arraste para cá");

  $id("up-queue").classList.toggle("hidden", !item);
  pendingUploadFile = item && item.file ? item.file : null;
  if (item) {
    const multi = items.length > 1;
    $id("up-pager-label").textContent = multi ? `Arquivo ${upload.index + 1} de ${items.length}` : "";
    $id("btn-up-prev").classList.toggle("hidden", !multi);
    $id("btn-up-next").classList.toggle("hidden", !multi);
    $id("btn-up-prev").disabled = upload.index === 0;
    $id("btn-up-next").disabled = upload.index === items.length - 1;
    $id("up-chips").classList.toggle("hidden", !multi);
    $id("up-chips").innerHTML = items.map((it, i) =>
      `<li><button type="button" class="up-chip up-chip-${it.status}" data-up-index="${i}"${i === upload.index ? ' aria-current="true"' : ""}>` +
      `<span class="up-dot" aria-hidden="true"></span>${escapeHtml(it.fields.friendly_name || (it.isText ? "Texto colado" : it.file.name))}` +
      `<span class="visually-hidden"> — ${STATUS_TEXT[it.status]}</span></button></li>`).join("");

    $id("up-item-name").textContent = item.isText ? "Texto colado" : item.file.name;
    Object.entries(FIELD_IDS).forEach(([key, id]) => { $id(id).value = item.fields[key] || ""; });
    const locked = item.status === "done" || item.status === "processing" || upload.running;
    Object.values(FIELD_IDS).forEach(id => { $id(id).disabled = locked; });
    $id("up-friendly-name").readOnly = replace;
    $id("up-code").readOnly = replace;
    $id("up-content-group").classList.toggle("hidden", !item.isText);
    $id("up-convert-box").classList.toggle("hidden", item.status === "done");
    $id("btn-up-remove").classList.toggle("hidden", upload.running || item.status === "done");
    $id("up-item-fields").classList.toggle("hidden", item.status === "done");
    renderBadge(item);

    const progress = $id("up-item-progress");
    progress.classList.toggle("hidden", item.status !== "processing");
    $id("progress-bar-fill").style.width = Math.max(5, item.percent) + "%";
    $id("progress-status-text").textContent = item.message || "Processando…";

    const box = $id("upload-status-box");
    box.classList.toggle("hidden", !["done", "error", "cancelled"].includes(item.status));
    box.className = "status-result" + (item.status === "done" ? "" : " text-danger") + (box.classList.contains("hidden") ? " hidden" : "");
    box.innerHTML = "";
    if (item.status === "done") {
      const p = document.createElement("p");
      p.textContent = item.message;
      const view = document.createElement("button");
      view.type = "button";
      view.className = "btn btn-secondary btn-sm";
      view.textContent = "Visualizar";
      view.addEventListener("click", () => openLibraryReader(item.doneCode));
      box.append(p, view);
    } else if (item.status === "error" || item.status === "cancelled") {
      box.textContent = item.message;
    }
  }

  const pending = items.filter(it => it.status === "pending").length;
  const finished = items.length > 0 && !upload.running && pending === 0;
  const submit = $id("btn-submit-upload");
  submit.classList.toggle("hidden", finished || upload.running);
  submit.disabled = pending === 0;
  submit.textContent = replace ? "Processar e substituir"
    : pending > 1 ? `Processar ${pending} arquivos` : "Processar";
  $id("btn-cancel-upload").classList.toggle("hidden", finished);
  $id("btn-cancel-upload").textContent = upload.running ? "Parar" : "Cancelar";
  $id("btn-up-more").classList.toggle("hidden", !finished);
  $id("btn-up-done").classList.toggle("hidden", !finished);
  // Fila encerrada: o próximo passo é "Adicionar outros arquivos" ou voltar, não arrastar mais.
  zone.classList.toggle("hidden", finished);
  $id("btn-up-paste").classList.toggle("hidden", finished || upload.running);
}

function renderBadge(item) {
  const badge = $id("up-item-badge");
  const existing = existingFor(item.fields);
  badge.className = "up-badge" + (existing ? " up-badge-replace" : "");
  badge.textContent = item.status !== "pending" ? STATUS_TEXT[item.status]
    : existing ? `Substitui ${existing.version_label || "a versão vigente"}` : "Documento novo";
}

function goToItem(i) {
  if (i < 0 || i >= upload.items.length) return;
  saveFields();
  upload.index = i;
  renderUpload();
}

function removeCurrentItem() {
  upload.items.splice(upload.index, 1);
  upload.index = Math.min(upload.index, upload.items.length - 1);
  if (upload.index < 0) upload.index = 0;
  renderUpload();
}

async function processQueue() {
  saveFields();
  const queue = upload.items.filter(it => it.status === "pending");
  const missing = queue.find(it => !it.fields.friendly_name || (it.isText && !it.fields.content));
  if (missing) {
    goToItem(upload.items.indexOf(missing));
    toast(missing.fields.friendly_name ? "Cole o texto do documento." : "Informe a categoria deste arquivo.", "toast-error");
    $id(missing.fields.friendly_name ? "up-content" : "up-friendly-name").focus();
    return;
  }
  const seen = new Map();
  for (const it of queue) {
    const key = it.fields.friendly_name.toUpperCase();
    if (seen.has(key)) {
      goToItem(upload.items.indexOf(it));
      toast(`Dois arquivos com a categoria "${it.fields.friendly_name}": um substituiria o outro. Mude a categoria de um deles.`, "toast-error");
      return;
    }
    seen.set(key, it);
  }
  const replacing = queue.map(it => [it, existingFor(it.fields)]).filter(([, d]) => d);
  if (replacing.length && !await confirmDialog(
    (replacing.length === 1
      ? `"${replacing[0][1].friendly_name}" ${replacing[0][1].version_label || ""} já está na biblioteca e será substituído pela nova versão.`
      : `${replacing.length} documentos já estão na biblioteca e serão substituídos: ` +
        replacing.map(([, d]) => d.friendly_name).join(", ") + ".") + " Continuar?",
    "Substituir")) return;

  upload.running = true;
  upload.stop = false;
  for (const item of queue) {
    if (upload.stop) break;
    upload.index = upload.items.indexOf(item);
    await ingestItem(item);
  }
  upload.running = false;
  upload.jobId = null;
  const firstError = upload.items.findIndex(it => it.status === "error");
  if (firstError >= 0) upload.index = firstError;
  renderUpload();
  loadCatalog();
}

async function ingestItem(item) {
  const f = item.fields;
  item.status = "processing";
  item.percent = 5;
  item.message = "Iniciando…";
  renderUpload();
  const startedAt = Date.now();
  try {
    const payload = {
      friendly_name: f.friendly_name, code: effectiveCode(f), version_label: f.version_label || "v1 · Vigente",
      effective_date: f.effective_date, async: true,
    };
    if (f.notes) payload.notes = f.notes;
    if (f.keywords) payload.keywords = f.keywords;
    if (item.file) {
      payload.filename = item.file.name;
      payload.content_b64 = await fileToBase64(item.file);
    } else {
      payload.content = f.content;
    }
    let data;
    for (;;) {
      const res = await apiFetch("/api/upload-category", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
      });
      data = await res.json();
      if (res.status !== 409) { if (!res.ok) throw new Error(data.error || "Falha no envio"); break; }
      // Outro documento ainda está sendo processado (por exemplo, em outra janela): espera a vez.
      if (upload.stop) throw new Error("Cancelado antes de começar.");
      item.message = "Aguardando outro processamento terminar…";
      renderUpload();
      await new Promise(r => setTimeout(r, 1500));
    }
    upload.jobId = data.job_id;
    const result = await pollJob(item, data.job_id, startedAt);
    item.status = "done";
    item.percent = 100;
    item.doneCode = payload.code;
    item.result = result;
    const n = result.total_chunks || 0;
    item.message = `${result.message || "Processado."} ${n} ${n === 1 ? "trecho indexado" : "trechos indexados"}.` +
      (result.purged ? ` A versão anterior (${result.purged.old_version_label}) foi para o histórico.` : "");
  } catch (err) {
    item.status = /cancel/i.test(err.message) ? "cancelled" : "error";
    item.message = item.status === "cancelled" ? "Processamento cancelado." : "Erro: " + err.message;
  }
  renderUpload();
}

function pollJob(item, jobId, startedAt) {
  // Uma consulta por vez: com o servidor ocupado, as requisições não se acumulam.
  return new Promise((resolve, reject) => {
    let busy = false;
    const timer = setInterval(async () => {
      if (busy) return;
      busy = true;
      try {
        const res = await apiFetch(`/api/upload-progress?job_id=${encodeURIComponent(jobId)}`);
        const job = await res.json();
        if (!res.ok) throw new Error(job.error || "Falha ao consultar o progresso");
        const elapsed = Math.floor((Date.now() - startedAt) / 1000);
        item.percent = Math.max(5, Math.min(100, job.percent || 5));
        item.message = `${item.percent}% · ${job.message || "Processando…"} (${elapsed}s)`;
        if (upload.items[upload.index] === item) {
          $id("progress-bar-fill").style.width = item.percent + "%";
          $id("progress-status-text").textContent = item.message;
        }
        if (job.status === "completed") { clearInterval(timer); resolve(job.result || {}); }
        else if (job.status === "failed" || job.status === "cancelled") {
          clearInterval(timer);
          reject(new Error(job.status === "cancelled" ? "cancelado" : (job.error || "Falha no processamento")));
        }
      } catch (err) {
        clearInterval(timer);
        reject(err);
      } finally {
        busy = false;
      }
    }, 400);
  });
}

async function cancelUpload() {
  if (!upload.running) {
    resetUpload();
    closeUploadPanel();
    return;
  }
  upload.stop = true;
  if (upload.jobId) {
    try {
      await apiFetch("/api/cancel-upload", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ job_id: upload.jobId }),
      });
      toast("Cancelamento solicitado. Os arquivos que faltavam continuam na fila.", "toast-info");
    } catch (err) {
      console.error("Erro ao cancelar:", err);
    }
  }
}

function openUploadPanel(mode, code) {
  const panel = $id("upload-panel");
  closeLibraryReader();
  if (panel.classList.contains("hidden")) {
    panel.classList.remove("hidden");
    $id("btn-show-upload").textContent = "Fechar";
  }
  if (!upload.running && upload.items.every(it => it.status !== "pending")) resetUpload();
  setUploadMode(mode || "new", code);
}

function closeUploadPanel() {
  $id("upload-panel").classList.add("hidden");
  $id("btn-show-upload").textContent = "Adicionar documentos";
}

function initUploadFlow() {
  $id("btn-show-upload").addEventListener("click", () => {
    if ($id("upload-panel").classList.contains("hidden")) openUploadPanel("new");
    else if (!upload.running) closeUploadPanel();
  });
  document.querySelectorAll("[data-upload-mode]").forEach(b =>
    b.addEventListener("click", () => { if (!upload.running) setUploadMode(b.dataset.uploadMode); }));
  $id("up-replace-select").addEventListener("change", () => {
    upload.items.forEach(item => Object.assign(item.fields, replaceTargetFields()));
    renderUpload();
  });
  const input = $id("up-file-input");
  const zone = $id("upload-dropzone");
  zone.addEventListener("click", () => { if (!upload.running) input.click(); });
  zone.addEventListener("keydown", e => {
    if ((e.key === "Enter" || e.key === " ") && !upload.running) { e.preventDefault(); input.click(); }
  });
  input.addEventListener("change", () => { saveFields(); addFiles(input.files || []); input.value = ""; });
  $id("btn-up-paste").addEventListener("click", () => { if (!upload.running) addTextItem(); });
  $id("btn-up-prev").addEventListener("click", () => goToItem(upload.index - 1));
  $id("btn-up-next").addEventListener("click", () => goToItem(upload.index + 1));
  $id("up-chips").addEventListener("click", e => {
    const b = e.target.closest("[data-up-index]");
    if (b) goToItem(Number(b.dataset.upIndex));
  });
  $id("btn-up-remove").addEventListener("click", removeCurrentItem);
  $id("btn-submit-upload").addEventListener("click", processQueue);
  $id("btn-cancel-upload").addEventListener("click", cancelUpload);
  $id("btn-up-more").addEventListener("click", () => { resetUpload(); input.click(); });
  $id("btn-up-done").addEventListener("click", () => { resetUpload(); closeUploadPanel(); });
  // Categoria e código mudam o selo "Substitui…" e o nome na fila enquanto se digita.
  ["up-friendly-name", "up-code"].forEach(id => $id(id).addEventListener("input", () => {
    saveFields();
    const item = currentItem();
    if (!item) return;
    renderBadge(item);
    const chip = document.querySelector(`[data-up-index="${upload.index}"]`);
    if (chip && chip.firstChild && chip.firstChild.nextSibling) chip.firstChild.nextSibling.textContent = item.fields.friendly_name || item.file.name;
  }));
  initGlobalDropzone();
}

// Chamado pelo arrastar-e-soltar global (app.js).
function openDocsUploadWithFiles(files) {
  document.querySelector('.nav-tab[data-tab="docs-view"]').click();
  openUploadPanel(upload.mode);
  saveFields();
  addFiles(files);
}

function replaceDocument(friendlyName, code) {
  openUploadPanel("replace", code);
}

// --- Leitor ------------------------------------------------------------------
const reader = { code: null, name: "", isPdf: false, mode: "text", blocks: [], hits: [], hit: -1 };

// Trechos vizinhos repetem o fim do anterior (CHUNK_OVERLAP): corta a repetição na leitura corrida.
function stripOverlap(prev, next) {
  const probe = next.slice(0, 40);
  if (probe.length < 20) return next;
  for (let pos = prev.lastIndexOf(probe); pos >= 0 && pos >= prev.length - 3000; pos = prev.lastIndexOf(probe, pos - 1)) {
    if (next.startsWith(prev.slice(pos))) return next.slice(prev.length - pos);
  }
  return next;
}

// Blocos de leitura: {type: "page"|"file"|"title"|"p", text, anchorOnly?}
const PACKAGE_FILE = /^-{3}\s*Arquivo do Pacote:\s*(.+?)\s*-{3}$/;
const norm = t => t.toLowerCase().replace(/\s+/g, " ").trim();
function buildBlocks(chunks) {
  const blocks = [];
  const pages = new Set(chunks.map(c => c.page_number || 1));
  let prevText = "", prevPage = null, prevTitle = null, prevFile = null;
  chunks.forEach(ch => {
    const page = ch.page_number || 1;
    let text = ch.content || "";
    if (page === prevPage) text = stripOverlap(prevText, text);
    else if (pages.size > 1) blocks.push({ type: "page", text: "Página " + page });
    const paras = [];
    text.split(/\n\s*\n|\n(?=\s*[-•–]\s)|\n(?=-{3}\s*Arquivo do Pacote)|(?<=-{3})\n/).map(t => t.trim()).filter(Boolean).forEach(t => {
      const file = PACKAGE_FILE.exec(t);
      if (!file) paras.push({ type: "p", text: t });
      else if (file[1] !== prevFile) { prevFile = file[1]; paras.push({ type: "file", text: file[1] }); }
    });
    // O título do trecho costuma ser o começo do próprio texto: aí vira só âncora do sumário.
    const title = (ch.section_title || "").replace(/^\[[^\]]+\]\s*/, "").trim();
    if (title && title !== prevTitle && title !== "Geral") {
      const firstP = paras.find(x => x.type === "p");
      const repeats = firstP && norm(firstP.text).startsWith(norm(title).replace(/\s\S*$/, ""));
      const block = { type: "title", text: title, anchorOnly: !!repeats };
      const fileIdx = paras.findIndex(x => x.type === "file");
      paras.splice(fileIdx >= 0 ? fileIdx + 1 : 0, 0, block);
    }
    blocks.push(...paras);
    prevText = ch.content || "";
    prevPage = page;
    prevTitle = title;
  });
  return blocks;
}

function renderReaderText() {
  const q = $id("reader-find").value.trim();
  const re = q.length >= 2 ? new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi") : null;
  let count = 0;
  const mark = text => {
    if (!re) return escapeHtml(text);
    let out = "", last = 0;
    text.replace(re, (m, idx) => {
      out += escapeHtml(text.slice(last, idx)) + `<mark data-hit="${count++}">` + escapeHtml(m) + "</mark>";
      last = idx + m.length;
      return m;
    });
    return out + escapeHtml(text.slice(last));
  };
  const toc = [];
  const html = reader.blocks.map((b, i) => {
    if (b.type === "page") return `<h4 class="reader-page-label" id="reader-b${i}">${escapeHtml(b.text)}</h4>`;
    if (b.type === "file") { toc.push(i); return `<h4 class="reader-file" id="reader-b${i}">${escapeHtml(b.text)}</h4>`; }
    if (b.type === "title") {
      toc.push(i);
      return b.anchorOnly ? `<span class="reader-anchor" id="reader-b${i}"></span>` : `<h4 class="reader-section" id="reader-b${i}">${mark(b.text)}</h4>`;
    }
    return `<p>${mark(b.text)}</p>`;
  }).join("");
  $id("reader-text").innerHTML = html || '<p class="field-hint">Este documento não tem texto extraído.</p>';
  $id("reader-toc").innerHTML = toc.length > 1
    ? toc.map(i => `<a href="#reader-b${i}" data-reader-jump="${i}" class="reader-toc-${reader.blocks[i].type}">${escapeHtml(reader.blocks[i].text)}</a>`).join("") : "";
  $id("reader-toc").classList.toggle("hidden", toc.length <= 1);
  reader.hits = [...$id("reader-text").querySelectorAll("mark")];
  reader.hit = -1;
  $id("reader-find-count").textContent = re ? (count ? `${count} ocorrência${count > 1 ? "s" : ""}` : "Nada encontrado") : "";
  if (count) stepHit(1);
}

function stepHit(dir) {
  if (!reader.hits.length) return;
  if (reader.hit >= 0) reader.hits[reader.hit].classList.remove("reader-hit-current");
  reader.hit = (reader.hit + dir + reader.hits.length) % reader.hits.length;
  const el = reader.hits[reader.hit];
  el.classList.add("reader-hit-current");
  el.scrollIntoView({ block: "center" });
  $id("reader-find-count").textContent = `${reader.hit + 1} de ${reader.hits.length}`;
}

function setReaderMode(mode) {
  reader.mode = mode === "original" && reader.isPdf ? "original" : "text";
  document.querySelectorAll("[data-reader-mode]").forEach(b => b.setAttribute("aria-checked", String(b.dataset.readerMode === reader.mode)));
  const original = reader.mode === "original";
  $id("reader-frame").classList.toggle("hidden", !original);
  $id("reader-text").classList.toggle("hidden", original);
  $id("reader-toc").classList.toggle("reader-toc-off", original);
  document.querySelector(".reader-find").classList.toggle("hidden", original);
  if (original && !$id("reader-frame").getAttribute("src")) $id("reader-frame").src = getDocumentFileUrl(reader.code);
}

async function openLibraryReader(code) {
  if (!code) return;
  document.querySelector('.nav-tab[data-tab="docs-view"]').click();
  closeUploadPanel();
  const view = $id("docs-view");
  view.classList.add("reading");
  $id("library-reader").classList.remove("hidden");
  $id("reader-title").textContent = "Carregando…";
  $id("reader-meta").textContent = "";
  $id("reader-text").innerHTML = "";
  $id("reader-find").value = "";
  $id("reader-frame").removeAttribute("src");
  reader.code = code;
  try {
    const res = await apiFetch(`/api/document?doc_code=${encodeURIComponent(code)}`);
    const data = await res.json();
    if (!res.ok || !data.document) throw new Error(data.error || "Documento não encontrado");
    const doc = data.document;
    reader.name = doc.friendly_name;
    reader.isPdf = (doc.file_type || "").toLowerCase() === ".pdf";
    $id("reader-title").textContent = `${doc.friendly_name} · ${doc.code}`;
    $id("reader-meta").textContent = [doc.version_label, doc.effective_date ? "vigência " + window.AtlasDate.isoToBr(doc.effective_date) : "",
      (doc.file_type || "").replace(".", "").toUpperCase(), `${doc.total_chunks} trechos`].filter(Boolean).join(" · ");
    const originalBtn = $id("btn-reader-original");
    originalBtn.disabled = !reader.isPdf;
    originalBtn.title = reader.isPdf ? "Ver o PDF original" : "Só PDFs abrem aqui. Use “Abrir no aplicativo” para ver o arquivo original.";
    reader.blocks = buildBlocks(data.chunks || []);
    renderReaderText();
    setReaderMode(reader.isPdf ? "original" : "text");
    $id("reader-text").scrollTop = 0;
  } catch (err) {
    $id("reader-title").textContent = "Não foi possível abrir o documento";
    $id("reader-text").innerHTML = `<p class="text-danger">${escapeHtml(err.message)}</p>`;
  }
}

function closeLibraryReader() {
  $id("docs-view").classList.remove("reading");
  $id("library-reader").classList.add("hidden");
  $id("reader-frame").removeAttribute("src");
}

function initLibraryReader() {
  $id("btn-reader-back").addEventListener("click", closeLibraryReader);
  document.querySelectorAll("[data-reader-mode]").forEach(b => b.addEventListener("click", () => setReaderMode(b.dataset.readerMode)));
  $id("btn-reader-convert").addEventListener("click", () => promptConvertDocument(reader.code, reader.name));
  $id("btn-reader-open").addEventListener("click", async () => {
    try {
      const res = await apiFetch("/api/open-document-file", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ doc_code: reader.code }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Falha ao abrir");
      toast("Arquivo aberto no aplicativo padrão.", "toast-success");
    } catch (err) {
      toast("Não foi possível abrir: " + err.message, "toast-error");
    }
  });
  let debounce = null;
  $id("reader-find").addEventListener("input", () => { clearTimeout(debounce); debounce = setTimeout(renderReaderText, 200); });
  $id("reader-find").addEventListener("keydown", e => {
    if (e.key === "Enter") { e.preventDefault(); stepHit(e.shiftKey ? -1 : 1); }
    if (e.key === "Escape") { $id("reader-find").value = ""; renderReaderText(); }
  });
  $id("btn-reader-find-prev").addEventListener("click", () => stepHit(-1));
  $id("btn-reader-find-next").addEventListener("click", () => stepHit(1));
  $id("reader-toc").addEventListener("click", e => {
    const a = e.target.closest("[data-reader-jump]");
    if (!a) return;
    e.preventDefault();
    const target = $id("reader-b" + a.dataset.readerJump);
    if (target) target.scrollIntoView({ block: "start" });
  });
}

document.addEventListener("DOMContentLoaded", () => {
  try { initLibraryReader(); } catch (err) { console.error("[Atlas] leitor da biblioteca:", err); }
});

// --- Checklists do Mapa (vínculo programa → categoria da biblioteca) ---------
let checklistPrograms = [];

async function loadChecklistLinks() {
  try {
    const res = await apiFetch("/api/checklists");
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Falha ao carregar");
    checklistPrograms = data.programs || [];
    renderChecklistLinks();
  } catch (err) {
    $id("checklist-links").innerHTML = `<p class="text-danger">${escapeHtml(err.message)}</p>`;
  }
}

function checklistStatus(p) {
  if (!p.category) return "Sem checklist";
  if (!p.doc) return "Documento não está mais na biblioteca";
  if (!p.total) return "Nenhum item reconhecido neste documento";
  const groups = p.groups.length;
  return `${p.total} ${p.total === 1 ? "item" : "itens"} em ${groups} ${groups === 1 ? "bloco" : "blocos"} · ${p.doc.version_label || ""}`;
}

function renderChecklistLinks() {
  const box = $id("checklist-links");
  if (!box) return;
  const options = catalogDocs.map(d => `<option value="${escapeHtml(d.friendly_name)}">${escapeHtml(d.friendly_name)} [${escapeHtml(d.code)}]</option>`).join("");
  box.innerHTML = checklistPrograms.map(p =>
    `<div class="checklist-link-row">` +
      `<label for="ck-${p.program}">${escapeHtml(p.label)}</label>` +
      `<select id="ck-${p.program}" data-ck-program="${p.program}"><option value="">Sem checklist</option>${options}</select>` +
      `<span class="field-hint${p.category && !p.total ? " text-danger" : ""}">${escapeHtml(checklistStatus(p))}</span>` +
      (p.doc ? `<button type="button" class="link-btn" data-ck-open="${escapeHtml(p.doc.code)}">Abrir</button>` : "<span></span>") +
    `</div>`).join("");
  checklistPrograms.forEach(p => {
    const sel = $id("ck-" + p.program);
    sel.value = p.category && [...sel.options].some(o => o.value === p.category) ? p.category : "";
  });
  const linked = checklistPrograms.filter(p => p.total).length;
  $id("checklists-summary").textContent = `${linked} de ${checklistPrograms.length} programas com checklist`;
}

document.addEventListener("DOMContentLoaded", () => {
  const box = $id("checklist-links");
  if (!box) return;
  box.addEventListener("change", async e => {
    const program = e.target.dataset.ckProgram;
    if (!program) return;
    try {
      const res = await apiFetch("/api/checklists/link", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ program, category: e.target.value }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Falha ao vincular");
      checklistPrograms = data.programs || [];
      renderChecklistLinks();
      const p = checklistPrograms.find(x => x.program === program);
      toast(p.category ? `Checklist do ${p.label}: ${checklistStatus(p)}.` : `${p.label} ficou sem checklist.`, p.category && !p.total ? "toast-error" : "toast-success");
    } catch (err) {
      toast("Não foi possível vincular: " + err.message, "toast-error");
      renderChecklistLinks();
    }
  });
  box.addEventListener("click", e => {
    const b = e.target.closest("[data-ck-open]");
    if (b) openLibraryReader(b.dataset.ckOpen);
  });
});
