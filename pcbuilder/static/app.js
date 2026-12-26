/* PC Builder — frontend (vanilla JS, sem dependências).
 * Todo o texto vindo da API entra no DOM via textContent/setAttribute (nunca innerHTML). */
"use strict";

// ---------------------------------------------------------------- helpers
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

/** h("div", {class: "x", onclick: fn}, child, "texto", [mais]) */
function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "dataset") Object.assign(el.dataset, v);
    else if (k === "value") el.value = v;
    else if (k === "checked" || k === "selected" || k === "disabled") el[k] = !!v;
    else el.setAttribute(k, v === true ? "" : String(v));
  }
  appendAll(el, children);
  return el;
}
function appendAll(el, children) {
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
}
function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }
function svg(tag, attrs) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, String(v));
  return el;
}
/** Ícones de traço simples (SVG construído via createElementNS; sem innerHTML). */
const ICONS = {
  lock: ["M7 11V7.5a5 5 0 0 1 10 0V11", "M5.5 11h13a1.5 1.5 0 0 1 1.5 1.5v7a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 19.5v-7A1.5 1.5 0 0 1 5.5 11Z"],
  unlock: ["M7 11V7.5a5 5 0 0 1 9.6-2", "M5.5 11h13a1.5 1.5 0 0 1 1.5 1.5v7a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 19.5v-7A1.5 1.5 0 0 1 5.5 11Z"],
  swap: ["M7 4 3 8l4 4", "M3 8h14", "M17 20l4-4-4-4", "M21 16H7"],
  edit: ["M15.5 4.5l4 4", "M17.5 2.5a2.1 2.1 0 0 1 3 3L8 18l-4.5 1.5L5 15Z"],
  x: ["M6 6l12 12", "M18 6 6 18"],
  external: ["M14 4h6v6", "M20 4l-9 9", "M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"],
  refresh: ["M20 12a8 8 0 1 1-2.35-5.65", "M20 4v4.5h-4.5"],
  chevron: ["M9 6l6 6-6 6"],
};
function icon(name) {
  const s = svg("svg", { viewBox: "0 0 24 24", class: "ico", "aria-hidden": "true", focusable: "false" });
  for (const d of ICONS[name] || []) s.append(svg("path", { d }));
  return s;
}
/** Remove emoji/símbolos no início de textos vindos do backend (ex.: "Suspeito" antigo com emoji). */
const cleanText = (t) => String(t ?? "").replace(/^[\p{Extended_Pictographic}\p{So}\u2190-\u2BFF\uFE0F\u200D\s]+/u, "");

/** Só deixa passar links http(s). */
function safeUrl(u) {
  try {
    const url = new URL(u, location.href);
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
  } catch { return null; }
}
function extLink(url, text, cls) {
  const href = safeUrl(url);
  if (!href) return null;
  return h("a", { href, target: "_blank", rel: "noopener noreferrer", class: cls, onclick: (e) => e.stopPropagation() }, text);
}

const eur = new Intl.NumberFormat("pt-PT", { style: "currency", currency: "EUR" });
const eur0 = new Intl.NumberFormat("pt-PT", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const fmtEur = (v) => (v === null || v === undefined || isNaN(v) ? "—" : eur.format(v));
const fmtEur0 = (v) => (v === null || v === undefined || isNaN(v) ? "—" : eur0.format(v));
const fmtDate = (iso) => {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  return d.toLocaleString("pt-PT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
};
function relTime(iso) {
  if (!iso) return "nunca";
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  const s = (Date.now() - d.getTime()) / 1000;
  if (s < 60) return "agora mesmo";
  if (s < 3600) return `há ${Math.round(s / 60)} min`;
  if (s < 86400) return `há ${Math.round(s / 3600)} h`;
  const days = Math.round(s / 86400);
  return days === 1 ? "ontem" : `há ${days} dias`;
}
const median = (arr) => {
  if (!arr.length) return null;
  const a = [...arr].sort((x, y) => x - y), m = a.length >> 1;
  return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
};

async function api(path, opts = {}) {
  const init = { method: opts.method || "GET", headers: {} };
  if (opts.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(opts.body);
  }
  const r = await fetch(path, init);
  let data = null;
  try { data = await r.json(); } catch { /* não-JSON */ }
  if (!r.ok && !(opts.allow || []).includes(r.status)) {
    const err = new Error(`Erro ${r.status} em ${path}`);
    err.status = r.status; err.data = data;
    throw err;
  }
  return data;
}

let toastTimer = null;
function toast(msg, isError = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.toggle("error", isError);
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, 3200);
}
function fail(e) { console.error(e); toast(e.message || String(e), true); }

// ---------------------------------------------------------------- state
const SLOT_ORDER = ["cpu", "motherboard", "ram", "gpu", "storage", "psu", "case", "cooler"];
const DEFAULT_CATS = {
  cpu: "Processador", gpu: "Placa gráfica", motherboard: "Motherboard", ram: "Memória RAM",
  storage: "Armazenamento", psu: "Fonte de alimentação", case: "Caixa", cooler: "Cooler CPU",
};
const SOURCE_NAMES = {
  pcdiga: "PCDiga", globaldata: "Globaldata", pccomponentes: "PcComponentes", worten: "Worten", fnac: "Fnac",
  kuantokusta: "KuantoKusta", olx: "OLX", custojusto: "CustoJusto", chip7: "Chip7", manual: "Manual",
};
const COND = { new: "Novo", used: "Usado" };
const LOCK_TIP = "A montagem automática mantém as peças fixadas e só troca as outras.";

/** Guarda preferências simples em localStorage. */
const store = {
  num(key, def) { const v = parseFloat(localStorage.getItem(key)); return isNaN(v) ? def : v; },
  bool(key, def) { const v = localStorage.getItem(key); return v === null ? def : v === "1"; },
  set(key, v) { localStorage.setItem(key, typeof v === "boolean" ? (v ? "1" : "0") : String(v)); },
};
const budget = {
  get() { return store.num("pcb.budget", 2500); },
  set(v) { store.set("pcb.budget", v); },
};
const prefs = {
  get auto() { return store.bool("pcb.autobuild", true); },
  set auto(v) { store.set("pcb.autobuild", !!v); },
  get used() { return store.bool("pcb.autobuild.used", false); },
  set used(v) { store.set("pcb.autobuild.used", !!v); },
  get mode() { return localStorage.getItem("pcb.autobuild.mode") === "max" ? "max" : "value"; },
  set mode(v) { localStorage.setItem("pcb.autobuild.mode", v === "max" ? "max" : "value"); },
};

const state = {
  meta: { categories: DEFAULT_CATS, spec_fields: {}, sources: [], last_run: null },
  deals: null,
  dealCat: "",
  dealCond: "",
  build: { items: [], check: { issues: [], summary: {} } },
  config: null,
  running: false,
  pollTimer: null,
  tab: "build",
  openEdit: new Set(),
  ab: null,        // último resultado de autobuild {total, budget, notes, ok}
  abBusy: false,
};

const catLabel = (c) => (state.meta.categories && state.meta.categories[c]) || DEFAULT_CATS[c] || c;
function srcName(id) {
  const s = (state.meta.sources || []).find((x) => x.id === id);
  return (s && s.name) || SOURCE_NAMES[id] || id || "—";
}
function allSources() {
  const list = (state.meta.sources || []).map((s) => ({ id: s.id, name: s.name, condition: s.condition }));
  if (!list.length) {
    for (const [id, name] of Object.entries(SOURCE_NAMES)) {
      if (id !== "manual") list.push({ id, name, condition: id === "olx" || id === "custojusto" ? "used" : "new" });
    }
  }
  return list;
}
function categoryKeys() {
  const keys = Object.keys(state.meta.categories || DEFAULT_CATS);
  return SLOT_ORDER.filter((c) => keys.includes(c)).concat(keys.filter((c) => !SLOT_ORDER.includes(c)));
}

const isSuspect = (o) => (o.reasons || []).some((r) => /suspeito/i.test(r));
const isSealed = (o) => String((o.specs || {}).listing_state || "").toLowerCase() === "novo";

/** Só os badges com significado: Usado, Novo selado, Suspeito. */
function badges(o) {
  return [
    o.condition === "used" && !isSealed(o) ? h("span", { class: "badge used" }, "Usado") : null,
    isSealed(o) ? h("span", { class: "badge sealed", title: "Anúncio de particular, artigo novo/selado" }, "Novo selado") : null,
    isSuspect(o) ? h("span", { class: "badge warn", title: "Preço invulgarmente baixo — confirma antes de comprar" }, "Suspeito") : null,
  ];
}
/** Texto discreto: "PCDiga · Lisboa · Profissional". */
function metaText(o, extra = []) {
  const s = o.specs || {};
  return [srcName(o.source), o.location || null,
    String(s.seller_type || "").toLowerCase() === "business" ? "Profissional" : null, ...extra]
    .filter(Boolean).join(" · ");
}

// ---------------------------------------------------------------- tabs
const TABS = ["build", "deals", "search", "settings"];
function showTab(name, opts = {}) {
  state.tab = name;
  for (const b of $$(".tab")) {
    const on = b.dataset.tab === name;
    b.classList.toggle("active", on);
    b.setAttribute("aria-selected", on ? "true" : "false");
  }
  for (const p of $$(".panel")) p.hidden = p.id !== `tab-${name}`;
  if (!opts.noHash) history.replaceState(null, "", `#${name}`);
  if (!opts.keepScroll) window.scrollTo(0, 0);
  if (name === "deals") loadDeals();
  if (name === "search") runSearch();
  if (name === "build") { loadBuild(); loadDeals(); }
  if (name === "settings") loadSettings();
}

// ---------------------------------------------------------------- header / status
function renderLastRun() {
  const lr = state.meta.last_run;
  const el = $("#last-run");
  if (state.running) el.textContent = "A recolher preços…";
  else if (!lr) el.textContent = "Ainda sem recolhas";
  else {
    el.textContent = `Atualizado ${relTime(lr.finished || lr.started)}`;
    el.title = `${fmtDate(lr.finished || lr.started)} · ${lr.n_offers ?? 0} ofertas`;
  }
  const btn = $("#refresh-btn");
  btn.classList.toggle("running", state.running);
  btn.disabled = state.running;
  $(".lbl", btn).textContent = state.running ? "A atualizar…" : "Atualizar";
  const cb = $("#collect-btn");
  if (cb) { cb.disabled = state.running; cb.textContent = state.running ? "A recolher…" : "Atualizar preços agora"; }
  renderCollectStatus();
}

async function startCollect() {
  try {
    const r = await api("/api/collect", { method: "POST", allow: [409] });
    if (r && r.started) toast("Recolha iniciada — pode demorar alguns minutos.");
    else toast("Já há uma recolha a decorrer.");
    state.running = true;
    renderLastRun();
    pollStatus();
  } catch (e) { fail(e); }
}

function pollStatus() {
  clearTimeout(state.pollTimer);
  const tick = async () => {
    try {
      const s = await api("/api/status");
      const wasRunning = state.running;
      state.running = !!s.running;
      state.meta.last_run = s.last_run;
      renderLastRun();
      if (state.running) state.pollTimer = setTimeout(tick, 3000);
      else if (wasRunning) {
        const lr = s.last_run || {};
        toast(`Recolha terminada: ${lr.n_offers ?? 0} ofertas${(lr.errors || []).length ? `, ${lr.errors.length} erro(s)` : ""}.`);
        state.deals = null;
        showTab(state.tab, { noHash: true, keepScroll: true });
      }
    } catch (e) {
      state.pollTimer = setTimeout(tick, 6000);
    }
  };
  tick();
}

function renderCollectStatus() {
  const box = $("#collect-status");
  if (!box) return;
  clear(box);
  const lr = state.meta.last_run;
  if (state.running) {
    box.append(h("p", {}, h("span", { class: "spinner", "aria-hidden": "true" }), "A recolher preços de todas as fontes… (verifica a cada 3 s)"));
    if (lr && !lr.finished) box.append(h("p", { class: "muted small" }, `Início: ${fmtDate(lr.started)}`));
    return;
  }
  if (!lr) { box.append(h("p", { class: "muted" }, "Ainda não foi feita nenhuma recolha.")); return; }
  box.append(
    h("div", { class: "stat-row" }, h("span", { class: "muted" }, "Última recolha"), h("span", {}, fmtDate(lr.started))),
    h("div", { class: "stat-row" }, h("span", { class: "muted" }, "Terminou"), h("span", {}, lr.finished ? fmtDate(lr.finished) : "não terminou")),
    h("div", { class: "stat-row" }, h("span", { class: "muted" }, "Ofertas recolhidas"), h("span", { class: "num" }, lr.n_offers ?? 0)),
  );
  const errs = lr.errors || [];
  if (errs.length) {
    box.append(h("p", { class: "small warn-text" }, `${errs.length} erro(s) por fonte:`),
      h("ul", { class: "errs" }, errs.slice(0, 30).map((e) => h("li", {}, e))));
  } else box.append(h("p", { class: "small ok-text" }, "Sem erros nas fontes."));
}

function emptyNoData(extra) {
  return h("div", { class: "empty" },
    h("strong", {}, "Ainda não há dados"),
    h("span", {}, extra || "Clica em «Atualizar preços agora» para recolher os preços das lojas."),
    h("button", { class: "btn btn-primary", onclick: startCollect, disabled: state.running }, state.running ? "A recolher…" : "Atualizar preços agora"));
}

// ---------------------------------------------------------------- Oportunidades
let dealsLoading = null;
async function loadDeals() {
  if (!state.deals) {
    const list = $("#deal-list");
    if (!list.firstChild) list.append(h("div", { class: "empty" }, "A carregar oportunidades…"));
    if (!dealsLoading) {
      dealsLoading = api("/api/deals").catch((e) => { fail(e); return []; });
    }
    const d = await dealsLoading;
    dealsLoading = null;
    if (!state.deals) state.deals = d || [];
  }
  renderDeals();
  renderHomeDeals();
}

function renderDeals() {
  const deals = state.deals || [];
  const counts = {};
  for (const d of deals) if (!state.dealCond || d.condition === state.dealCond) counts[d.category] = (counts[d.category] || 0) + 1;
  const total = Object.values(counts).reduce((a, b) => a + b, 0);

  const sel = clear($("#deal-cat"));
  sel.append(h("option", { value: "" }, `Todas as categorias (${total})`));
  for (const c of categoryKeys()) sel.append(h("option", { value: c }, `${catLabel(c)} (${counts[c] || 0})`));
  sel.value = state.dealCat;

  const seg = clear($("#deal-cond"));
  for (const [k, l] of [["", "Todos"], ["new", "Novo"], ["used", "Usado"]]) {
    seg.append(h("button", { type: "button", class: state.dealCond === k ? "active" : "", "aria-pressed": state.dealCond === k ? "true" : "false",
      onclick: () => { state.dealCond = k; renderDeals(); } }, l));
  }

  const list = clear($("#deal-list"));
  const shown = deals.filter((d) => (!state.dealCat || d.category === state.dealCat) && (!state.dealCond || d.condition === state.dealCond));
  if (!deals.length) {
    list.append(state.meta.last_run
      ? h("div", { class: "empty" }, h("strong", {}, "Sem oportunidades hoje"),
          h("span", {}, "Nenhuma oferta recente está abaixo do mercado ou desceu de preço. Vê todos os preços em «Pesquisar»."))
      : emptyNoData());
    return;
  }
  if (!shown.length) {
    list.append(h("div", { class: "empty" }, h("strong", {}, "Nada nesta categoria"), h("span", {}, "Experimenta outro filtro.")));
    return;
  }
  shown.sort((a, b) => b.score - a.score);
  for (const d of shown) list.append(dealCard(d));
}

function renderHomeDeals() {
  const box = $("#home-deals");
  if (!box) return;
  clear(box);
  const deals = [...(state.deals || [])].filter((d) => !isSuspect(d)).sort((a, b) => b.score - a.score).slice(0, 6);
  if (!deals.length) {
    box.append(h("p", { class: "muted small" }, state.deals ? "Sem oportunidades hoje." : "A carregar…"));
    return;
  }
  for (const d of deals) box.append(dealCard(d, { compact: true }));
}

function dealCard(d, opts = {}) {
  const suspect = isSuspect(d);
  const below = d.market_median ? Math.round(100 * (1 - d.price / d.market_median)) : null;
  const reasons = d.reasons || [];
  const mainReason = reasons.find((r) => !/suspeito|⚠/i.test(r)) || reasons[0];
  const rest = reasons.filter((r) => r !== mainReason);
  const more = h("div", { class: "deal-more", hidden: true },
    rest.length ? h("ul", { class: "reasons" }, rest.map((r) => h("li", { class: /suspeito|⚠/i.test(r) ? "warn" : "" }, cleanText(r)))) : null,
    h("div", { class: "chart-box" }));
  const card = h("article", { class: "card deal" + (suspect ? " suspect" : "") + (opts.compact ? " compact" : "") },
    h("div", { class: "deal-top" },
      h("span", { class: "eyebrow" }, catLabel(d.category)),
      h("span", { class: "badges" }, badges(d))),
    h("div", { class: "deal-title", title: d.title }, d.title),
    h("div", { class: "meta" }, metaText(d)),
    h("div", { class: "price-row" },
      h("span", { class: "price" }, fmtEur(d.price)),
      d.old_price && d.old_price > d.price ? h("span", { class: "old" }, fmtEur(d.old_price)) : null,
      below !== null && below > 0 ? h("span", { class: "below", title: `Mediana do mercado: ${fmtEur(d.market_median)}` }, `−${below}%`) : null),
    mainReason ? h("p", { class: "reason" }, cleanText(mainReason)) : null,
    opts.compact ? null : more,
    h("div", { class: "deal-foot" },
      opts.compact ? h("span") : h("button", { class: "btn btn-link btn-sm", type: "button", "aria-expanded": "false",
        onclick: (e) => { e.stopPropagation(); toggleMore(d.id, more, e.currentTarget); } }, "Detalhes"),
      h("span", { class: "deal-actions" },
        extLink(d.url, ["Ver", icon("external")], "btn btn-ghost btn-sm"),
        h("button", { class: "btn btn-primary btn-sm", type: "button", title: "Guardar na montagem (fica fixada)",
          onclick: (e) => { e.stopPropagation(); addOffer(d.id); } }, "Guardar"))));
  return card;
}

async function toggleMore(id, box, btn) {
  const open = box.hidden;
  box.hidden = !open;
  btn.setAttribute("aria-expanded", open ? "true" : "false");
  btn.textContent = open ? "Menos" : "Detalhes";
  if (!open) return;
  const chart = $(".chart-box", box);
  clear(chart).append(h("span", { class: "muted small" }, "A carregar histórico…"));
  try {
    const hist = await api(`/api/offers/${encodeURIComponent(id)}/history`);
    clear(chart).append(priceChart(hist));
  } catch (e) { clear(chart).append(h("span", { class: "muted small" }, "Não foi possível carregar o histórico.")); }
}

/** Gráfico de linha simples em SVG feito à mão (cores via CSS). */
function priceChart(hist) {
  if (!hist || !hist.length) return h("span", { class: "muted small" }, "Sem histórico de preços.");
  if (hist.length === 1) return h("span", { class: "muted small" }, `Só há um registo (${hist[0].day}: ${fmtEur(hist[0].price)}) — o histórico cresce a cada recolha diária.`);
  const W = 320, H = 80, P = { l: 4, r: 4, t: 8, b: 8 };
  const prices = hist.map((p) => p.price);
  let min = Math.min(...prices), max = Math.max(...prices);
  if (max - min < 1) { min -= 1; max += 1; }
  const x = (i) => P.l + (i * (W - P.l - P.r)) / (hist.length - 1);
  const y = (v) => P.t + (1 - (v - min) / (max - min)) * (H - P.t - P.b);
  const pts = hist.map((p, i) => `${x(i).toFixed(1)},${y(p.price).toFixed(1)}`);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Histórico de preço", class: "chart" });
  s.append(svg("path", { class: "chart-area", d: `M${pts[0]} L${pts.join(" L")} L${x(hist.length - 1)},${H - P.b} L${x(0)},${H - P.b} Z` }));
  s.append(svg("polyline", { class: "chart-line", points: pts.join(" ") }));
  hist.forEach((p, i) => {
    const last = i === hist.length - 1;
    const c = svg("circle", { class: last ? "chart-dot" : "chart-hit", cx: x(i), cy: y(p.price), r: last ? 3 : 6 });
    const t = svg("title");
    t.textContent = `${p.day}: ${fmtEur(p.price)}`;
    c.append(t);
    s.append(c);
  });
  return h("div", {},
    s,
    h("div", { class: "chart-meta" },
      h("span", {}, hist[0].day),
      h("span", {}, `mín ${fmtEur(Math.min(...prices))} · máx ${fmtEur(Math.max(...prices))}`),
      h("span", {}, hist[hist.length - 1].day)));
}

/** Guarda uma oferta na montagem e fixa-a para a montagem automática não a trocar. */
async function addOffer(id) {
  try {
    state.build = await api("/api/build", { method: "POST", body: { offer_id: id } });
    await lockNewest();
    updateBuildCount();
    toast("Peça guardada e fixada na montagem.");
  } catch (e) { fail(e); }
}
async function lockNewest() {
  const items = state.build.items || [];
  if (!items.length) return;
  const newest = items.reduce((a, b) => (b.id > a.id ? b : a));
  try {
    state.build = await api(`/api/build/${encodeURIComponent(newest.id)}`, { method: "PATCH", body: { locked: true } });
  } catch (e) { console.warn("Não foi possível fixar a peça", e); }
}

// ---------------------------------------------------------------- Pesquisar
function setupSearchForm() {
  const f = $("#search-form");
  const cat = f.elements.category;
  appendAll(clear(cat), [h("option", { value: "" }, "Todas"), categoryKeys().map((c) => h("option", { value: c }, catLabel(c)))]);
  const src = f.elements.source;
  const cur = src.value;
  appendAll(clear(src), [h("option", { value: "" }, "Todas"), allSources().map((s) => h("option", { value: s.id }, s.name))]);
  src.value = cur;
  let t = null;
  f.addEventListener("input", (e) => {
    clearTimeout(t);
    t = setTimeout(runSearch, e.target.name === "q" || e.target.name === "max_price" ? 350 : 0);
  });
  f.addEventListener("submit", (e) => { e.preventDefault(); runSearch(); });
}

let searchSeq = 0;
async function runSearch() {
  const f = $("#search-form");
  const params = new URLSearchParams();
  for (const k of ["category", "condition", "source", "q", "max_price", "sort"]) {
    const v = f.elements[k].value.trim();
    if (v) params.set(k, v);
  }
  params.set("limit", "1000");
  const seq = ++searchSeq;
  const out = $("#search-results");
  try {
    const rows = await api("/api/offers?" + params.toString());
    if (seq !== searchSeq) return;
    renderSearch(rows, f.elements.group.checked);
  } catch (e) { fail(e); clear(out); }
}

function renderSearch(rows, group) {
  const out = clear($("#search-results"));
  if (!rows.length) {
    const anyFilter = $$("#search-form input:not([type=checkbox]), #search-form select").some((el) => el.name !== "sort" && el.value);
    out.append(anyFilter || state.meta.last_run
      ? h("div", { class: "empty" }, h("strong", {}, "Sem resultados"), h("span", {}, "Ajusta os filtros ou adiciona uma pesquisa em «Definições»."))
      : emptyNoData());
    return;
  }
  if (group) return renderGrouped(out, rows);
  out.append(h("p", { class: "result-meta" }, `${rows.length} ofertas`));
  const tbody = h("tbody");
  for (const r of rows) tbody.append(offerRow(r));
  out.append(h("div", { class: "table-wrap card flush" }, h("table", { class: "table" },
    h("thead", {}, h("tr", {},
      h("th", {}, "Produto"), h("th", { class: "hide-sm" }, "Categoria"),
      h("th", { class: "r" }, "Preço"), h("th", { class: "hide-sm r" }, "Visto"), h("th", {}, ""))),
    tbody)));
}

const addBtn = (id, label = "Adicionar", title = "Guardar na montagem (fica fixada)") =>
  h("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: (e) => { e.stopPropagation(); addOffer(id); }, title }, label);
const priceCell = (r) => h("td", { class: "r num price-cell" }, fmtEur(r.price),
  r.old_price && r.old_price > r.price ? h("div", { class: "old" }, fmtEur(r.old_price)) : null);

function offerRow(r) {
  return h("tr", {},
    h("td", { class: "title-cell" }, extLink(r.url, r.title) || r.title,
      h("div", { class: "row-meta" }, h("span", {}, metaText(r)), badges(r))),
    h("td", { class: "hide-sm muted" }, catLabel(r.category)),
    priceCell(r),
    h("td", { class: "hide-sm muted small r" }, relTime(r.last_seen)),
    h("td", { class: "r" }, addBtn(r.id)),
  );
}

const catRank = (c) => { const i = categoryKeys().indexOf(c); return i < 0 ? 99 : i; };

function groupSubRow(r) {
  return h("tr", { class: "sub" },
    h("td", { class: "title-cell" }, extLink(r.url, r.title) || r.title,
      h("div", { class: "row-meta" }, h("span", {}, metaText(r)), badges(r))),
    h("td", { class: "hide-sm muted small" }, relTime(r.last_seen)),
    priceCell(r),
    h("td", { class: "hide-sm" }), h("td", {}),
    h("td", { class: "r" }, addBtn(r.id)));
}

function renderGrouped(out, rows) {
  const groups = new Map();
  for (const r of rows) {
    const key = (r.specs && r.specs.model) || r.title.toLowerCase();
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(r);
  }
  const list = [...groups.entries()].map(([model, offers]) => {
    offers.sort((a, b) => a.price - b.price);
    const newPrices = offers.filter((o) => o.condition === "new").map((o) => o.price);
    return {
      model, offers,
      min: offers[0].price,
      med: median(newPrices.length ? newPrices : offers.map((o) => o.price)),
      shops: new Set(offers.map((o) => o.source)).size,
      category: offers[0].category,
    };
  }).sort((a, b) => catRank(a.category) - catRank(b.category) || a.min - b.min);

  out.append(h("p", { class: "result-meta" }, `${list.length} modelos · ${rows.length} ofertas · clica numa linha para ver as ofertas`));
  const tbody = h("tbody");
  for (const g of list) {
    const best = g.offers[0];
    const subRows = g.offers.map(groupSubRow);
    subRows.forEach((r) => { r.hidden = true; });
    const row = h("tr", { class: "group-row", tabindex: 0, "aria-expanded": "false" },
      h("td", { class: "title-cell" }, h("span", { class: "caret", "aria-hidden": "true" }, icon("chevron")), h("strong", {}, g.model),
        h("div", { class: "row-meta" }, best.title)),
      h("td", { class: "hide-sm muted" }, catLabel(g.category)),
      h("td", { class: "r num price-cell" }, fmtEur(g.min), h("div", { class: "row-meta" }, srcName(best.source))),
      h("td", { class: "r num hide-sm muted" }, fmtEur(g.med)),
      h("td", { class: "r num muted" }, `${g.shops} loja${g.shops === 1 ? "" : "s"}`),
      h("td", { class: "r" }, addBtn(best.id, "Adicionar", "Guarda a oferta mais barata (fica fixada)")),
    );
    const toggle = () => {
      const open = row.classList.toggle("open");
      row.setAttribute("aria-expanded", open ? "true" : "false");
      subRows.forEach((r) => { r.hidden = !open; });
    };
    row.addEventListener("click", toggle);
    row.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target === row) toggle(); });
    tbody.append(row, ...subRows);
  }
  out.append(h("div", { class: "table-wrap card flush" }, h("table", { class: "table" },
    h("thead", {}, h("tr", {},
      h("th", {}, "Modelo"), h("th", { class: "hide-sm" }, "Categoria"), h("th", { class: "r" }, "Mínimo"),
      h("th", { class: "r hide-sm" }, "Mediana"), h("th", { class: "r" }, "Lojas"), h("th", {}, ""))),
    tbody)));
}

function searchCategory(cat) {
  const f = $("#search-form");
  f.reset();
  f.elements.category.value = cat;
  f.elements.group.checked = true;
  showTab("search");
}

// ---------------------------------------------------------------- Montagem
async function loadBuild() {
  try { state.build = await api("/api/build"); } catch (e) { fail(e); }
  renderBuild();
}
function updateBuildCount() {
  const n = (state.build.items || []).length;
  const pill = $("#build-count");
  pill.hidden = !n;
  pill.textContent = n;
  renderBuild();
}

async function patchItem(id, body, msg) {
  try {
    state.build = await api(`/api/build/${encodeURIComponent(id)}`, { method: "PATCH", body });
    updateBuildCount();
    if (msg) toast(msg);
  } catch (e) { fail(e); }
}
async function removeItem(id) {
  try {
    state.build = await api(`/api/build/${encodeURIComponent(id)}`, { method: "DELETE" });
    updateBuildCount();
    toast("Peça removida.");
  } catch (e) { fail(e); }
}

const buildTotal = () => {
  const sum = (state.build.check || {}).summary || {};
  const items = state.build.items || [];
  return sum.total_price ?? items.reduce((a, i) => a + (i.price || 0) * (i.qty || 1), 0);
};

function renderBuild() {
  renderSummary();
  const items = state.build.items || [];
  const slots = clear($("#build-slots"));
  const cats = categoryKeys();
  for (const c of cats) {
    const mine = items.filter((i) => i.category === c);
    if (!mine.length) {
      slots.append(h("div", { class: "slot empty-slot" },
        h("div", { class: "slot-cat" }, catLabel(c)),
        h("div", { class: "slot-body muted" }, "Por escolher"),
        h("div", { class: "slot-actions" },
          h("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: () => searchCategory(c) }, "Escolher"))));
      continue;
    }
    for (const it of mine) slots.append(buildItem(it));
  }
  for (const it of items.filter((i) => !cats.includes(i.category))) slots.append(buildItem(it));
  renderSide();
}

function buildItem(it) {
  const locked = !!it.locked;
  const edit = editPanel(it);
  const editBtn = h("button", { class: "icon-btn", type: "button", title: "Editar preço, quantidade e especificações",
    "aria-label": "Editar", "aria-expanded": edit.hidden ? "false" : "true",
    onclick: () => {
      edit.hidden = !edit.hidden;
      editBtn.setAttribute("aria-expanded", edit.hidden ? "false" : "true");
      if (edit.hidden) state.openEdit.delete(it.id); else state.openEdit.add(it.id);
    } }, icon("edit"));
  const qty = it.qty && it.qty > 1 ? ` × ${it.qty}` : "";
  return h("div", { class: "slot" + (locked ? " is-locked" : "") },
    h("div", { class: "slot-cat" }, catLabel(it.category)),
    h("div", { class: "slot-body" },
      h("div", { class: "slot-title" }, extLink(it.url, it.title) || it.title),
      h("div", { class: "row-meta" }, h("span", {}, metaText(it, [`adicionado ${relTime(it.added_at)}`])), badges(it))),
    h("div", { class: "slot-price num" }, fmtEur((it.price || 0) * (it.qty || 1)), qty ? h("span", { class: "muted small" }, qty) : null),
    h("div", { class: "slot-actions" },
      h("button", { class: "icon-btn lock" + (locked ? " on" : ""), type: "button", "aria-label": locked ? "Desafixar peça" : "Fixar peça",
        "aria-pressed": locked ? "true" : "false",
        title: (locked ? "Fixada — " : "Não fixada — ") + LOCK_TIP,
        onclick: () => patchItem(it.id, { locked: !locked }, locked ? "Peça desafixada: a montagem automática pode trocá-la." : "Peça fixada: a montagem automática mantém-na.") },
        icon(locked ? "lock" : "unlock")),
      h("button", { class: "icon-btn", type: "button", title: "Procurar alternativa", "aria-label": "Procurar alternativa", onclick: () => searchCategory(it.category) }, icon("swap")),
      editBtn,
      h("button", { class: "icon-btn danger", type: "button", title: "Remover", "aria-label": "Remover", onclick: () => removeItem(it.id) }, icon("x"))),
    edit);
}

/** Painel de edição (preço, quantidade e especificações) — escondido por defeito. */
function editPanel(it) {
  const box = h("div", { class: "slot-edit", hidden: !state.openEdit.has(it.id) });
  const qty = h("input", { type: "number", min: 1, step: 1, value: it.qty || 1 });
  qty.addEventListener("change", () => patchItem(it.id, { qty: Math.max(1, parseInt(qty.value, 10) || 1) }));
  const price = h("input", { type: "number", min: 0, step: "0.01", value: it.price ?? "" });
  price.addEventListener("change", () => patchItem(it.id, { price: price.value === "" ? null : parseFloat(price.value) }));
  box.append(h("div", { class: "edit-row" },
    h("label", {}, "Preço unitário (€)", price),
    h("label", {}, "Quantidade", qty)));

  const fields = (state.meta.spec_fields || {})[it.category] || [];
  const specs = it.specs || {};
  const known = new Set(fields.map((f) => f.key));
  const extraKeys = Object.keys(specs).filter((k) => !known.has(k));
  box.append(h("h3", {}, "Especificações"));
  const grid = h("div", { class: "spec-grid" });
  const inputs = [];
  for (const f of fields) {
    let input;
    const v = specs[f.key];
    if (f.type === "select" && Array.isArray(f.options)) {
      input = h("select", {}, h("option", { value: "" }, "—"),
        f.options.map((o) => h("option", { value: String(o), selected: String(v) === String(o) }, String(o))));
      if (v !== undefined && !f.options.map(String).includes(String(v))) input.append(h("option", { value: String(v), selected: true }, String(v)));
    } else {
      input = h("input", { type: f.type === "number" ? "number" : "text", value: v ?? "", step: f.type === "number" ? "any" : null });
    }
    inputs.push({ key: f.key, type: f.type, input });
    grid.append(h("label", {}, f.label || f.key, input));
  }
  box.append(grid);

  const kvBox = h("div");
  const kvRows = [];
  const addKv = (k = "", v = "") => {
    const ki = h("input", { value: k, placeholder: "chave", "aria-label": "Chave" });
    const vi = h("input", { value: typeof v === "object" ? JSON.stringify(v) : v, placeholder: "valor", "aria-label": "Valor" });
    const row = h("div", { class: "kv-row" }, ki, vi);
    const entry = { ki, vi, orig: k, row, removed: false };
    row.append(h("button", { class: "icon-btn danger", type: "button", title: "Apagar", "aria-label": "Apagar campo", onclick: () => { entry.removed = true; row.hidden = true; } }, icon("x")));
    kvRows.push(entry);
    kvBox.append(row);
  };
  for (const k of extraKeys) addKv(k, specs[k]);
  if (fields.length && extraKeys.length) box.append(h("div", { class: "eyebrow kv-title" }, "Outros dados"));
  box.append(kvBox);

  const save = () => {
    const out = {};
    for (const { key, type, input } of inputs) {
      const raw = input.value.trim();
      out[key] = raw === "" ? "" : type === "number" ? Number(raw) : raw;
    }
    for (const e of kvRows) {
      const k = e.ki.value.trim();
      if (e.orig && (e.removed || k !== e.orig)) out[e.orig] = "";
      if (!e.removed && k) {
        const raw = e.vi.value.trim();
        out[k] = raw !== "" && !isNaN(Number(raw)) ? Number(raw) : raw;
      }
    }
    patchItem(it.id, { specs: out }, "Especificações guardadas.");
  };
  box.append(h("div", { class: "spec-actions" },
    h("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: () => addKv() }, "Adicionar campo"),
    h("button", { class: "btn btn-primary btn-sm", type: "button", onclick: save }, "Guardar")));
  return box;
}

function psuWatts(items) {
  for (const i of items) {
    if (i.category !== "psu") continue;
    const s = i.specs || {};
    for (const k of ["wattage", "watts", "power_w", "w"]) if (s[k]) return Number(s[k]);
    const m = /(\d{3,4})\s?w\b/i.exec(i.title || "");
    if (m) return Number(m[1]);
  }
  return null;
}

/** Faixa de resumo: só atualiza textos (não recria o slider enquanto é arrastado). */
function renderSummary() {
  const items = state.build.items || [];
  const check = state.build.check || {};
  const issues = check.issues || [];
  const missing = (check.summary || {}).missing || [];
  const total = buildTotal();
  const b = budget.get();
  const diff = b - total;

  $("#sum-total").textContent = fmtEur0(total);
  const rest = $("#sum-rest");
  $("#sum-rest-lbl").textContent = diff < 0 ? "Acima do orçamento" : "Restante";
  rest.textContent = fmtEur0(Math.abs(diff));
  rest.classList.toggle("bad", diff < 0);
  const meter = $("#sum-meter");
  meter.style.width = `${b > 0 ? Math.min(100, (100 * total) / b).toFixed(1) : 0}%`;
  meter.parentElement.classList.toggle("over", diff < 0);

  const problems = issues.filter((i) => i.level === "error" || i.level === "warning").length;
  const toConfirm = issues.filter((i) => i.level === "info").length;
  const cl = $("#sum-compat");
  cl.classList.remove("ok", "bad", "neutral");
  if (!items.length) { cl.textContent = "Sem peças"; cl.classList.add("neutral"); }
  else if (problems) { cl.textContent = `${problems} problema${problems === 1 ? "" : "s"}`; cl.classList.add("bad"); }
  else {
    const parts = [];
    if (missing.length) parts.push(`faltam ${missing.length}`);
    if (toConfirm) parts.push(`${toConfirm} por confirmar`);
    cl.textContent = parts.length ? `Compatível · ${parts.join(" · ")}` : "Tudo compatível";
    cl.classList.add("ok");
  }

  $("#summary").classList.toggle("busy", state.abBusy);
  $("#build-slots").classList.toggle("busy", state.abBusy);
  $("#ab-status").textContent = state.abBusy ? "A escolher peças…" : "";
  renderNotes();
}

function renderNotes() {
  const ul = clear($("#ab-notes"));
  const ab = state.ab;
  const notes = (ab && ab.notes) || [];
  ul.hidden = !notes.length;
  ul.classList.toggle("warn", !!ab && ab.ok === false);
  for (const n of notes) ul.append(h("li", {}, cleanText(n)));
}

function renderSide() {
  const side = clear($("#build-side"));
  const items = state.build.items || [];
  const check = state.build.check || { issues: [], summary: {} };
  const sum = check.summary || {};

  // compatibilidade
  const comp = h("div", { class: "card", id: "compat-box" }, h("h2", {}, "Compatibilidade"));
  const issues = check.issues || [];
  if (!items.length) comp.append(h("p", { class: "muted small" }, "Adiciona peças para verificar a compatibilidade."));
  else if (!issues.length) comp.append(h("p", { class: "ok-text" }, "Nenhum problema detetado."));
  const order = { error: 0, warning: 1, info: 2 };
  const sorted = [...issues].sort((a, b) => (order[a.level] ?? 3) - (order[b.level] ?? 3));
  if (sorted.length) {
    comp.append(h("ul", { class: "issues" }, sorted.map((i) => h("li", { class: "issue " + (i.level || "info") },
      h("span", { class: "dot", "aria-hidden": "true" }),
      h("span", {}, cleanText(i.message),
        (i.parts || []).length ? h("span", { class: "parts" }, i.parts.map(catLabel).join(" · ")) : null)))));
  }
  const missing = sum.missing || [];
  if (missing.length) {
    comp.append(h("div", { class: "eyebrow", style: "margin-top:14px" }, "Em falta"),
      h("div", { class: "missing" }, missing.map((c) => h("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: () => searchCategory(c) }, catLabel(c)))));
  }
  side.append(comp);

  // energia
  const pw = psuWatts(items) || sum.psu_w || null;
  const est = sum.est_watts, rec = sum.recommended_psu_w;
  const energy = h("div", { class: "card" }, h("h2", {}, "Energia"),
    h("div", { class: "stat-row" }, h("span", { class: "muted" }, "Consumo estimado"), h("span", { class: "num" }, est ? `${est} W` : "—")),
    h("div", { class: "stat-row" }, h("span", { class: "muted" }, "Fonte recomendada"), h("span", { class: "num" }, rec ? `≥ ${rec} W` : "—")),
    h("div", { class: "stat-row" }, h("span", { class: "muted" }, "Fonte escolhida"), h("span", { class: "num" + (rec && pw && pw < rec ? " bad" : "") }, pw ? `${pw} W` : "—")));
  if (est && pw) {
    const load = Math.min(100, (100 * est) / pw);
    energy.append(h("div", { class: "meter" + (rec && pw < rec ? " over" : "") }, h("span", { style: `width:${load.toFixed(0)}%` })),
      h("div", { class: "muted small" }, `Carga estimada ${load.toFixed(0)}% da fonte`));
  }
  side.append(energy);
}

// ---------------------------------------------------------------- Montagem automática
let abTimer = null, abSeq = 0;
function scheduleAutobuild(delay = 700) {
  clearTimeout(abTimer);
  abTimer = setTimeout(runAutobuild, delay);
}
async function runAutobuild() {
  clearTimeout(abTimer);
  const seq = ++abSeq;
  state.abBusy = true;
  renderSummary();
  let r = null;
  try {
    r = await api("/api/autobuild", { method: "POST", body: { budget: budget.get(), used: prefs.used, mode: prefs.mode } });
  } catch (e) {
    if (seq !== abSeq) return;
    if (e.data && (e.data.autobuild || e.data.items)) r = e.data;
    else {
      state.ab = { ok: false, notes: [e.status === 404
        ? "A montagem automática ainda não está disponível neste servidor."
        : `Não foi possível montar automaticamente (${e.message}).`] };
      state.abBusy = false;
      renderSummary();
      return;
    }
  }
  if (seq !== abSeq) return; // houve outro pedido entretanto
  state.abBusy = false;
  if (r && Array.isArray(r.items)) state.build = { items: r.items, check: r.check || { issues: [], summary: {} } };
  state.ab = (r && r.autobuild) || null;
  updateBuildCount();
  if (state.ab && state.ab.ok === false) toast("Montagem mantida — vê as notas no resumo.", true);
}

function setupSummary() {
  const range = $("#budget-range"), num = $("#budget-num");
  const auto = $("#opt-auto"), used = $("#opt-used");
  const b = budget.get();
  range.value = b; num.value = b;
  const paint = () => {
    const min = +range.min, max = +range.max, v = Math.max(min, Math.min(max, +range.value));
    range.style.setProperty("--p", `${(100 * (v - min)) / (max - min)}%`);
  };
  paint();
  range.addEventListener("input", paint);
  num.addEventListener("input", () => requestAnimationFrame(paint));
  const modeBtns = $$("#opt-mode button");
  const paintMode = () => modeBtns.forEach((btn) => {
    const on = btn.dataset.mode === prefs.mode;
    btn.classList.toggle("active", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  });
  paintMode();
  modeBtns.forEach((btn) => btn.addEventListener("click", () => {
    if (btn.dataset.mode === prefs.mode) return;
    prefs.mode = btn.dataset.mode;
    paintMode();
    if (prefs.auto) scheduleAutobuild(200);
  }));
  auto.checked = prefs.auto; used.checked = prefs.used;

  const onBudget = (v, fromRange) => {
    if (isNaN(v) || v <= 0) return;
    budget.set(v);
    if (fromRange) num.value = v; else range.value = v;
    renderSummary();
    if (prefs.auto) scheduleAutobuild();
  };
  range.addEventListener("input", () => onBudget(parseFloat(range.value), true));
  num.addEventListener("input", () => onBudget(parseFloat(num.value), false));
  num.addEventListener("change", () => {
    const v = Math.max(300, Math.min(20000, parseFloat(num.value) || budget.get()));
    num.value = v;
    onBudget(v, false);
  });
  auto.addEventListener("change", () => {
    prefs.auto = auto.checked;
    toast(auto.checked ? "Montagem automática ligada — muda o orçamento para escolher peças." : "Montagem automática desligada.");
  });
  used.addEventListener("change", () => {
    prefs.used = used.checked;
    if (prefs.auto) scheduleAutobuild(200);
  });
  $("#ab-run").addEventListener("click", () => runAutobuild());
  $("#sum-compat").addEventListener("click", (e) => {
    e.preventDefault();
    const box = $("#compat-box");
    if (box) box.scrollIntoView({ behavior: "smooth", block: "start" });
  });
}

function setupManualForm() {
  const f = $("#manual-form");
  appendAll(clear(f.elements.category), [categoryKeys().map((c) => h("option", { value: c }, catLabel(c)))]);
  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    const body = { category: f.elements.category.value, title: f.elements.title.value.trim() };
    if (!body.title) return;
    if (f.elements.price.value !== "") body.price = parseFloat(f.elements.price.value);
    const url = f.elements.url.value.trim();
    if (url) {
      if (!safeUrl(url)) { toast("O link tem de começar por http:// ou https://", true); return; }
      body.url = url;
    }
    try {
      state.build = await api("/api/build", { method: "POST", body });
      await lockNewest();
      f.reset();
      updateBuildCount();
      toast("Peça adicionada e fixada.");
    } catch (err) { fail(err); }
  });
}

// ---------------------------------------------------------------- Definições
const THRESHOLDS = [
  ["price_drop_pct", "Descida de preço mínima (%)", "vs. mínimo dos últimos 30 dias"],
  ["below_market_pct", "Novo abaixo da mediana (%)", "vs. mediana das lojas para o mesmo modelo"],
  ["used_below_new_pct", "Usado abaixo do novo (%)", "vs. mediana do preço novo"],
  ["shop_discount_pct", "Promoção da loja (%)", "vs. preço riscado"],
];

async function loadSettings() {
  renderSources();
  renderCollectStatus();
  try {
    state.config = await api("/api/searches");
  } catch (e) { fail(e); state.config = { searches: [], deals: {} }; }
  renderSearchesTable();
}

function renderSources() {
  const ul = clear($("#source-list"));
  const real = state.meta.sources || [];
  for (const s of allSources()) ul.append(h("li", {}, h("span", {}, s.name), h("span", { class: "muted small" }, COND[s.condition] || s.condition)));
  if (!real.length) ul.append(h("li", { class: "muted small" }, "Nenhum scraper registado no servidor ainda — lista prevista."));
}

function renderSearchesTable() {
  const cfg = state.config || { searches: [], deals: {} };
  const table = clear($("#searches-table"));
  const tbody = h("tbody");
  const cats = categoryKeys();
  const row = (s) => {
    const tr = h("tr", {},
      h("td", {}, h("select", { name: "category", "aria-label": "Categoria" }, cats.map((c) => h("option", { value: c, selected: s.category === c }, catLabel(c))))),
      h("td", {}, h("input", { name: "query", value: s.query || "", placeholder: "ex.: RTX 5080", required: true, "aria-label": "Pesquisa" })),
      h("td", {}, h("input", { name: "min_price", type: "number", min: 0, value: s.min_price ?? "", "aria-label": "Preço mínimo" })),
      h("td", {}, h("input", { name: "max_price", type: "number", min: 0, value: s.max_price ?? "", "aria-label": "Preço máximo" })),
      h("td", { class: "r" }, h("button", { class: "icon-btn danger", type: "button", title: "Remover", "aria-label": "Remover pesquisa", onclick: () => tr.remove() }, icon("x"))));
    return tr;
  };
  for (const s of cfg.searches || []) tbody.append(row(s));
  table.append(h("thead", {}, h("tr", {}, h("th", {}, "Categoria"), h("th", {}, "Pesquisa"), h("th", {}, "Mín. €"), h("th", {}, "Máx. €"), h("th", {}, ""))), tbody);
  $("#add-search").onclick = () => { const tr = row({ category: "gpu" }); tbody.append(tr); $("input", tr).focus(); };

  const th = clear($("#thresholds"));
  const d = cfg.deals || {};
  for (const [k, label, hint] of THRESHOLDS) {
    th.append(h("label", {}, label, h("input", { type: "number", min: 0, max: 100, step: 1, name: k, value: d[k] ?? "" }), h("span", { class: "small muted" }, hint)));
  }
}

async function saveSettings() {
  const searches = [];
  for (const tr of $$("#searches-table tbody tr")) {
    const g = (n) => $(`[name=${n}]`, tr).value.trim();
    if (!g("query")) continue;
    const s = { category: g("category"), query: g("query") };
    if (g("min_price") !== "") s.min_price = Number(g("min_price"));
    if (g("max_price") !== "") s.max_price = Number(g("max_price"));
    searches.push(s);
  }
  const deals = { ...((state.config || {}).deals || {}) };
  for (const [k] of THRESHOLDS) {
    const v = $(`#thresholds [name=${k}]`).value;
    if (v !== "") deals[k] = Number(v);
  }
  const body = { ...(state.config || {}), searches, deals };
  try {
    state.config = await api("/api/searches", { method: "PUT", body });
    state.deals = null;
    renderSearchesTable();
    toast(`Definições guardadas (${searches.length} pesquisas).`);
  } catch (e) { fail(e); }
}

// ---------------------------------------------------------------- arranque
async function init() {
  for (const b of $$(".tab")) b.addEventListener("click", () => showTab(b.dataset.tab));
  $("#refresh-btn .spin-icon").append(icon("refresh"));
  $("#refresh-btn").addEventListener("click", startCollect);
  $("#collect-btn").addEventListener("click", startCollect);
  $("#save-searches").addEventListener("click", saveSettings);
  $("#deal-cat").addEventListener("change", (e) => { state.dealCat = e.target.value; renderDeals(); });
  try {
    const meta = await api("/api/meta");
    state.meta = { ...state.meta, ...meta };
    if (!meta.categories || !Object.keys(meta.categories).length) state.meta.categories = DEFAULT_CATS;
  } catch (e) { fail(e); }
  setupSummary();
  setupSearchForm();
  setupManualForm();
  try { state.build = await api("/api/build"); } catch { /* mostrado ao abrir o separador */ }
  updateBuildCount();
  renderLastRun();
  const hash = location.hash.slice(1);
  showTab(TABS.includes(hash) ? hash : "build", { noHash: true });
  window.addEventListener("hashchange", () => {
    const t = location.hash.slice(1);
    if (t !== state.tab && TABS.includes(t)) showTab(t, { noHash: true });
  });
  pollStatus();
  setInterval(renderLastRun, 60000);
}

document.addEventListener("DOMContentLoaded", init);
