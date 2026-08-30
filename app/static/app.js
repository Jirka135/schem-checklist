"use strict";

const $ = (s, el = document) => el.querySelector(s);
const fmtN = new Intl.NumberFormat("cs-CZ");
const esc = (s) => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const SECTIONS = [
  { key: "materials", title: "🧱 Bloky a předměty" },
  { key: "fluids", title: "🪣 Kbelíky a tekutiny" },
  { key: "entities", title: "🖼️ Entity" },
];

const state = {
  data: null, storeKey: null, checked: {},
  filter: "", hideDone: false, sortKey: "count", sortDir: -1,
};

// ---------- upload ----------
const drop = $("#drop"), fileInput = $("#file");
drop.addEventListener("click", () => fileInput.click());
["dragover", "dragenter"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "dragend"].forEach(ev => drop.addEventListener(ev, () => drop.classList.remove("over")));
drop.addEventListener("drop", e => {
  e.preventDefault(); drop.classList.remove("over");
  const f = e.dataTransfer.files && e.dataTransfer.files[0];
  if (f) handleFile(f);
});
fileInput.addEventListener("change", () => { const f = fileInput.files[0]; if (f) handleFile(f); fileInput.value = ""; });
$("#btn-demo").addEventListener("click", loadDemo);

async function handleFile(f) {
  setStatus(`Načítám ${f.name}…`);
  try {
    const buf = await f.arrayBuffer();
    const key = await fileKey(buf, f);
    const fd = new FormData();
    fd.append("file", f, f.name);
    const res = await fetch("/api/parse", { method: "POST", body: fd });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.detail || `Chyba serveru (HTTP ${res.status})`);
    setStatus("");
    show(body, "schemcheck:" + key);
  } catch (err) {
    setStatus("⚠️ " + (err.message || err), true);
  }
}

async function loadDemo() {
  setStatus("Načítám demo…");
  try {
    const res = await fetch("/api/demo");
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.detail || "Demo se nepodařilo načíst.");
    setStatus("");
    show(body, "schemcheck:demo");
  } catch (err) { setStatus("⚠️ " + (err.message || err), true); }
}

async function fileKey(buf, f) {
  try {
    const h = await crypto.subtle.digest("SHA-256", buf);
    return [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, "0")).join("");
  } catch {
    // http bez TLS nemá crypto.subtle – stačí jméno + velikost
    return "f-" + f.name + "-" + buf.byteLength;
  }
}

function setStatus(msg, isError = false) {
  const el = $("#status");
  el.textContent = msg;
  el.classList.toggle("error", isError);
}

// ---------- persistence ----------
function loadSaved() {
  try {
    const raw = localStorage.getItem(state.storeKey);
    state.checked = raw ? (JSON.parse(raw).checked || {}) : {};
  } catch { state.checked = {}; }
}
function save() {
  try {
    localStorage.setItem(state.storeKey, JSON.stringify({ checked: state.checked, name: state.data.name, ts: Date.now() }));
  } catch { /* plné/zakázané úložiště – checklist jen nepřežije reload */ }
}

// ---------- render ----------
function show(data, storeKey) {
  state.data = data;
  state.storeKey = storeKey;
  loadSaved();
  $("#result").hidden = false;
  renderMeta();
  renderSections();
  renderRows();
  if (window.SchemViewer) {
    if (data.voxels) window.SchemViewer.show(data.voxels, data.name);
    else if (data.voxelsNote) window.SchemViewer.showNote(data.voxelsNote);
    else window.SchemViewer.hide();
  }
  $("#result").scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderMeta() {
  const d = state.data;
  $("#schem-name").textContent = d.name || "schematik";
  $("#schem-format").textContent = d.format;
  const chips = [
    ["Rozměry", `${d.size.x} × ${d.size.y} × ${d.size.z}`],
    ["Umístěných bloků", fmtN.format(d.totalBlocks)],
    ["Druhů položek", fmtN.format(d.itemKinds)],
  ];
  if (d.regionCount > 1) chips.push(["Regionů", d.regionCount]);
  $("#meta-chips").innerHTML = chips.map(([k, v]) => `<span class="chip"><b>${esc(k)}:</b> ${esc(v)}</span>`).join("");
}

function renderSections() {
  const d = state.data;
  let html = "";
  for (const sec of SECTIONS) {
    if (!d[sec.key] || !d[sec.key].length) continue;
    html += `
    <div class="card section" data-sec="${sec.key}">
      <h3>${sec.title} <span class="muted count-badge"></span></h3>
      ${sec.key === "fluids" ? '<p class="muted small">Počet = kolik zdrojových bloků naliješ; kbelík je znovupoužitelný.</p>' : ""}
      <table>
        <thead><tr>
          <th class="c-check"></th>
          <th class="sortable" data-sort="name">Položka</th>
          <th class="sortable c-num" data-sort="count">Počet</th>
          <th class="c-bd">Stacky</th>
        </tr></thead>
        <tbody></tbody>
      </table>
      <div class="empty muted" hidden>Nic tu není (filtr / vše hotovo).</div>
    </div>`;
  }
  if (d.ignored && d.ignored.length) {
    html += `
    <div class="card section">
      <details>
        <summary>🚫 Ignorované bloky (${d.ignored.length}) — nedají se položit nebo vznikají samy</summary>
        <ul class="ignored">
          ${d.ignored.map(i => `<li><b>${esc(i.name || i.item)}</b> × ${fmtN.format(i.count)}${i.reason ? ` <span class="muted">– ${esc(i.reason)}</span>` : ""}</li>`).join("")}
        </ul>
      </details>
    </div>`;
  }
  $("#sections").innerHTML = html;

  $("#sections").querySelectorAll("tbody").forEach(tb => {
    tb.addEventListener("click", e => {
      const tr = e.target.closest("tr[data-id]");
      if (!tr) return;
      const id = tr.dataset.id;
      if (state.checked[id]) delete state.checked[id];
      else state.checked[id] = true;
      save();
      renderRows();
    });
  });
  $("#sections").querySelectorAll("th.sortable").forEach(th => {
    th.addEventListener("click", () => {
      const k = th.dataset.sort;
      if (state.sortKey === k) state.sortDir *= -1;
      else { state.sortKey = k; state.sortDir = k === "count" ? -1 : 1; }
      renderRows();
    });
  });
}

function rowId(secKey, item) { return secKey[0] + ":" + item; }

function renderRows() {
  const d = state.data;
  const f = state.filter.trim().toLowerCase();
  for (const sec of SECTIONS) {
    const cardEl = $(`#sections .section[data-sec="${sec.key}"]`);
    if (!cardEl) continue;
    const list = d[sec.key] || [];
    let rows = list.map(m => {
      const id = rowId(sec.key, m.item);
      return { ...m, id, done: !!state.checked[id] };
    });
    const total = rows.length;
    const doneCount = rows.filter(r => r.done).length;
    if (f) rows = rows.filter(r => r.name.toLowerCase().includes(f) || r.item.toLowerCase().includes(f));
    if (state.hideDone) rows = rows.filter(r => !r.done);
    rows.sort((a, b) => {
      const va = state.sortKey === "count" ? a.count : a.name;
      const vb = state.sortKey === "count" ? b.count : b.name;
      return (va < vb ? -1 : va > vb ? 1 : 0) * state.sortDir;
    });
    cardEl.querySelector(".count-badge").textContent = `${doneCount}/${total}`;
    const tbody = cardEl.querySelector("tbody");
    tbody.innerHTML = rows.map(r => `
      <tr data-id="${esc(r.id)}" class="${r.done ? "done" : ""}">
        <td class="c-check"><input type="checkbox" ${r.done ? "checked" : ""} tabindex="-1"></td>
        <td><span class="nm">${esc(r.name)}</span> <span class="mid">${esc(r.item)}</span>${r.note ? `<div class="muted small">${esc(r.note)}</div>` : ""}</td>
        <td class="c-num">${fmtN.format(r.count)}</td>
        <td class="c-bd muted">${esc(breakdown(r.count, r.stackSize))}</td>
      </tr>`).join("");
    cardEl.querySelector(".empty").hidden = rows.length > 0;
    cardEl.querySelector("table").hidden = rows.length === 0;
  }
  renderProgress();
}

function renderProgress() {
  const d = state.data;
  let items = 0, done = 0, blocks = 0, blocksDone = 0;
  for (const sec of SECTIONS) {
    for (const m of d[sec.key] || []) {
      items++;
      const isDone = !!state.checked[rowId(sec.key, m.item)];
      if (isDone) done++;
      if (sec.key === "materials") {
        blocks += m.count;
        if (isDone) blocksDone += m.count;
      }
    }
  }
  const pct = blocks ? Math.round(100 * blocksDone / blocks) : 0;
  $("#progress-bar").style.width = pct + "%";
  $("#progress-text").textContent = `Hotovo ${done} z ${items} položek · ${pct} % materiálu`;
}

function breakdown(count, ss) {
  if (!ss || ss <= 1 || count < ss) return "";
  const shCap = ss * 27;
  const sh = Math.floor(count / shCap);
  const rest = count % shCap;
  const st = Math.floor(rest / ss);
  const ks = rest % ss;
  const parts = [];
  if (sh) parts.push(sh + (sh === 1 ? " shulker" : sh < 5 ? " shulkery" : " shulkerů"));
  if (st) parts.push(st + " st");
  if (ks) parts.push(ks + " ks");
  return parts.join(" + ");
}

// ---------- controls ----------
$("#search").addEventListener("input", e => { state.filter = e.target.value; renderRows(); });
$("#hide-done").addEventListener("change", e => { state.hideDone = e.target.checked; renderRows(); });
$("#btn-reset").addEventListener("click", () => {
  if (!confirm("Odškrtnout všechno?")) return;
  state.checked = {};
  save();
  renderRows();
});
$("#btn-copy").addEventListener("click", async () => {
  const text = asText();
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
  }
  flash($("#btn-copy"), "Zkopírováno ✓");
});
$("#btn-csv").addEventListener("click", () => {
  const d = state.data;
  const lines = ["sekce;polozka;nazev;pocet;hotovo"];
  for (const sec of SECTIONS) {
    for (const m of d[sec.key] || []) {
      const done = state.checked[rowId(sec.key, m.item)] ? "1" : "0";
      lines.push([sec.key, m.item, m.name, m.count, done].join(";"));
    }
  }
  const blob = new Blob(["﻿" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = (d.name || "schematik") + "-material.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
});

function asText() {
  const d = state.data;
  const out = [`Materiál – ${d.name} (${d.size.x}×${d.size.y}×${d.size.z}, ${fmtN.format(d.totalBlocks)} bloků)`];
  for (const sec of SECTIONS) {
    const list = d[sec.key] || [];
    if (!list.length) continue;
    out.push("", sec.title.replace(/^\S+\s/, "") + ":");
    for (const m of list) {
      const done = state.checked[rowId(sec.key, m.item)] ? "x" : " ";
      const bd = breakdown(m.count, m.stackSize);
      out.push(`[${done}] ${fmtN.format(m.count)}× ${m.name}${bd ? `  (${bd})` : ""}`);
    }
  }
  return out.join("\n");
}

function flash(btn, msg) {
  const orig = btn.textContent;
  btn.textContent = msg;
  setTimeout(() => { btn.textContent = orig; }, 1500);
}
