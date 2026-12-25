"use strict";
const $ = s => document.querySelector(s), main = $("#main");
const h = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const KEY = { "X-FXS-Key": new URLSearchParams(location.search).get("key") || "" };      // proves that we are the app's own window
const answer = async r => { const j = await r.json(); if (!r.ok) throw Error(j.error); return j; };
const get = u => fetch(u, { headers: KEY }).then(answer);
const post = (u, b = {}) => fetch(u, { method: "POST", headers: { ...KEY, "Content-Type": "application/json" }, body: JSON.stringify(b) }).then(answer);

/* Errors go to app.log, so that a blank window can be explained. */
let told = 0;
const tell = text => { if (told++ < 20) post("/api/log", { text }).catch(() => {}); };
addEventListener("error", e => tell(`error: ${e.message} (${String(e.filename).split("/").pop()}:${e.lineno})`));
addEventListener("unhandledrejection", e => tell(`error: ${e.reason}`));
addEventListener("securitypolicyviolation", e => tell(`error: blocked ${e.violatedDirective} ${e.blockedURI}`));

let S = null, J = [], cfg = {}, st = {}, upd = null, stamp = -1;
let view = "week", sel = null, q = "", grp = "all", sort = ["chance", 1], asking = null;
const drafts = {};               // unsaved plans, per pair; own = the user changed a level
const FRAMES = { W: "1W", D: "1D", "4H": "240" };      // ours -> TradingView's
let frame = "W", bars = {}, shown = "", graph = null, host = null;
const sheets = {}, sheet = s => sheets[s] ||= { items: [], past: [] };      // drawings, per pair

/* ---------- formatting ---------- */
const dp = p => p.price >= 1000 ? 2 : p.pip === .01 ? 3 : p.price >= 20 ? 3 : 5;
const px = (p, v) => v == null ? "–" : v.toFixed(dp(p));
const sgn = (v, d = 2) => { const s = Math.abs(v).toFixed(d); return (+s ? v > 0 ? "+" : "−" : "") + s; };
const pct = (v, d = 0) => (v * 100).toFixed(d) + "%";
const money = v => new Intl.NumberFormat("en-US", { style: "currency", currency: cfg.currency, maximumFractionDigits: v < 100 && cfg.currency !== "JPY" ? 2 : 0 }).format(v);
const when = (s, o = { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) => new Date(s * 1000).toLocaleString(LANG === "zh" ? "zh-CN" : "en-GB", o);
const runText = (p, short) => !p.dir ? t("runFlat") : t((p.dir > 0 ? "runUp" : "runDown") + (p.run === 1 ? "1" : short ? "S" : ""), { a: p.run });
const RATED = ["high", "medium", "low"], rated = p => RATED.includes(p.list), rate = k => pct(S.evidence.rows[k].win);
const turn = p => `<span class="turn">${p.side > 0 ? "↑" : "↓"} ${t(p.side > 0 ? "up" : "down")}</span>`;
const by = l => S.pairs.filter(p => p.list === l), cur = () => S.pairs.find(p => p.symbol === sel);

/* ---------- shell ---------- */
const problem = () => h(STR["err_" + st.error] ? t("err_" + st.error) : st.error);
/* Writes only what has changed. The page asks for news all the time, and a button that is renewed
   between pressing and releasing the mouse never gets the click. */
const write = (s, html) => { const e = $(s); if (e.html !== html) e.innerHTML = e.html = html; };
function shell() {
  document.documentElement.lang = LANG === "zh" ? "zh-CN" : "en";
  const open = J.filter(r => r.status === "open").length;
  const n = { week: S ? by("high").length + by("medium").length : "", pairs: S ? S.pairs.length : "", journal: open || "", evidence: "" };
  write("#tabs", Object.keys(n).map(k => `<button data-v="${k}" ${view === k ? 'aria-current="page"' : ""}><span>${t(k)}</span><span class="num">${n[k]}</span></button>`).join(""));
  write("#scan", t("refresh")); $("#scan").disabled = !!st.scanning;
  write("#lang", LANG === "zh" ? "English" : "中文");
  write("#status", st.scanning ? t("scanning", { a: st.done, b: st.total || "…" }) : st.error && S ? STR["err_" + st.error] ? problem() : t("scanFail") : S ? t("updated", { a: when(S.generated, { weekday: "short", hour: "2-digit", minute: "2-digit" }) }) + (S.errors.length ? " · " + t("missing", { a: names(S.errors) }) : "") : "");
  write("#ver", !upd ? "" : upd.update_available ? `<button class="link" id="upd">${t("update", { a: h(upd.latest) })}</button>` : "v" + h(upd.current));
}
function render() {
  main.className = S && view === "week" ? "weekly" : "";
  shell();
  if (!S) { main.innerHTML = `<header><h1>${t("first")}</h1><p class="soft">${st.error && !st.scanning ? problem() : t("firstSub")}</p></header><progress max="${st.total || 1}" value="${st.done || 0}"></progress>`; return; }
  ({ week: weekView, pairs: pairsView, journal: journalView, evidence: evidenceView })[view]();
}

/* ---------- this week ---------- */
const listed = () => ["high", "medium", "low", "streak"].flatMap(by);
const names = ps => { const n = ps.slice(0, 3).map(p => h(p.name)); return ps.length > 3 ? n.join(LANG === "zh" ? "、" : ", ") + t("more", { a: LANG === "zh" ? ps.length : ps.length - 3 }) : n.length < 2 ? n.join("") : n.slice(0, -1).join(LANG === "zh" ? "、" : ", ") + t("and") + n.at(-1); };

function weekView() {
  const best = ["high", "medium"].find(k => by(k).length), th = S.theme, max = Math.max(3, ...S.strength.map(x => Math.abs(x.score)));
  if (!cur()) sel = (listed()[0] || S.pairs[0]).symbol;
  let rank = 0;
  main.innerHTML = `<div class="side"><header><h1>${best ? t("h_" + best, { a: names(best === "high" ? by(best) : by(best).slice(0, 1)) }) : t("h_none")}</h1>${best ? `<p class="soft">${t("hSub", { a: rate(best) })}</p>` : ""}</header>
  <section>${["high", "medium", "low", "streak"].map(k => !by(k).length ? "" : `<div class="group ${k}"><div class="row"><h2>${t("g_" + k)}</h2><span class="soft num">${t("gRate", { a: rate(k === "streak" ? "streak_only" : k) })}</span></div>${by(k).map(p => pairRow(p, k === "streak" ? "" : ++rank)).join("")}</div>`).join("")}${th && th.count > 2 ? `<p class="soft">${t("theme_" + th.side, { a: th.count, b: th.of, c: ccyName(th.ccy) })}</p>` : ""}</section>
  <section><h2>${t("strength")}</h2><p class="soft">${t("strengthSub")}</p><div class="strength">${S.strength.map(x => `<div><span>${h(x.ccy)}</span><i><b class="${x.score < 0 ? "neg" : ""}" style="width:${Math.abs(x.score) / max * 50}%"></b></i><span class="num">${sgn(x.score, 1)}</span></div>`).join("")}</div></section>
  <p class="soft">${t("closed", { a: when(S.closed_at, { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }), b: when(S.next_close) })}</p></div>
  <section class="work"><div class="board" id="detail"></div></section>`;
  detail();
}
const pairRow = (p, n) => `<button class="pair" data-p="${h(p.symbol)}" aria-pressed="${p.symbol === sel}"><span class="rank num">${n}</span><span>${h(p.name)}<small>${runText(p, true)}</small></span><span class="end">${rated(p) ? turn(p) : ""}<small class="num">${sgn(p.stretch, 1)} ATR</small></span></button>`;

const statFor = p => rated(p) ? p.list : p.list === "exotic" ? "streak_exotic" : p.list === "streak" ? "streak_only" : "baseline";
function reasons(p) {
  const far = Math.abs(p.stretch), withMove = p.dir === -p.side, li = (ok, text, tip) => `<li class="${ok ? "yes" : ""}"><span aria-hidden="true">${ok ? "✓" : "–"}</span><div>${text}<small>${tip}</small></div></li>`;
  return `<ul class="why">${li(far >= 2, t(p.stretch > 0 ? "far_above" : "far_below", { a: far.toFixed(1) }), t(far >= 2 ? "farTip" : "farBad"))}
  ${li(withMove && p.run >= 3, runText(p), withMove && p.run >= 3 ? "" : t("runBad"))}
  ${li(p.group === "cross", t({ cross: "kindCross", major: "kindMajor", exotic: "kindExotic" }[p.group]), t({ cross: "kindCrossTip", major: "kindMajorTip", exotic: "kindExoticTip" }[p.group]))}</ul>`;
}
function defaults(p, side = p.side) {
  const entry = p.price, stop = side > 0 ? Math.min(p.low3, entry) - .5 * p.atr : Math.max(p.high3, entry) + .5 * p.atr;
  let target = entry + (p.ema - entry) / 2;                      // halfway back to the average
  if (side * (target - entry) < .1 * p.atr) target = entry + side * p.atr;
  return { side, entry: px(p, entry), stop: px(p, stop), target: px(p, target), note: "" };
}
function size(p, d) {
  const e = +d.entry, s = +d.stop, g = +d.target, risk = d.side * (e - s), gain = d.side * (g - e);
  if (!(risk > 0 && gain > 0 && s > 0)) return { bad: "badPlan" };
  const quote = p.symbol.slice(3, 6), perLot = 1e5 * S.usd[quote] / S.usd[cfg.currency], unknown = [cfg.currency, quote].find(c => !S.usd[c]);      // never guess a rate: the lots would be wrong
  const lots = Math.floor(cfg.balance * cfg.risk / 100 / (risk * perLot) * 100 + 1e-6) / 100;
  return { lots, loss: lots * risk * perLot, win: lots * gain * perLot, rr: gain / risk, rp: risk / p.pip, gp: gain / p.pip, unknown, bad: unknown ? "noRate" : lots > 0 && isFinite(lots) ? null : "tooSmall" };
}
function detail() {
  const p = cur(), d = drafts[sel] ||= defaults(p), r = S.evidence.rows[statFor(p)];
  const level = k => `<label class="lv ${k}"><span>${t(k)}</span><input id="f-${k}" inputmode="decimal" autocomplete="off" value="${h(d[k])}"><small class="num" id="d-${k}"></small></label>`;
  $("#detail").innerHTML = `<div class="bar"><b class="sym">${h(p.name)}</b><span class="num sym" id="now"></span>
  ${rated(p) ? `<b class="tag ${p.list}">${t("c_" + p.list)}</b><span class="soft">${t(p.side > 0 ? "turnUp" : "turnDown")}</span>` : `<span class="soft">${t("c_none")}</span>`}
  <span class="acts"><span class="seg" role="group" aria-label="${t("frame")}">${Object.keys(FRAMES).map(f => `<button data-f="${f}" aria-pressed="${f === frame}">${t("f_" + f)}</button>`).join("")}</span><button class="btn icon" id="fit" title="${t("fit")}" aria-label="${t("fit")}"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8a5 5 0 1 0 1.6-3.7M3 2.5V5h2.5"/></svg></button><a class="btn" id="tv" target="_blank" rel="noopener" title="${t("tv")}">TradingView ↗</a><button class="btn icon" id="big" title="${t("big")}" aria-label="${t("big")}" aria-pressed="${document.body.classList.contains("big")}"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10 2.5h3.5V6M6 13.5H2.5V10M13.5 2.5 9.3 6.7M2.5 13.5l4.2-4.2"/></svg></button></span>
  ${p.late ? `<p class="warn">${t("late")}</p>` : ""}${p.noisy ? `<p class="warn">${t("noisy")}</p>` : ""}</div>
  <div class="plot"><div class="pens" role="group" aria-label="${t("pens")}">${Object.entries(PENS).map(([k, icon]) => `<button data-pen="${k}" title="${penName(k)}" aria-label="${penName(k)}"><svg viewBox="0 0 16 16" aria-hidden="true">${icon}</svg></button>`).join("")}</div>
  <div class="pane" id="plot"><div class="leg num" id="leg"></div><p class="msg soft" id="msg"></p><div class="menu" id="menu" role="menu" hidden></div><p class="toast" id="toast" role="status" hidden></p></div></div>
  <div class="dock"><section><div class="row"><h2>${t("plan")}</h2><div class="seg"><button data-side="1" aria-pressed="${d.side > 0}">${t("buy")}</button><button data-side="-1" aria-pressed="${d.side < 0}">${t("sell")}</button></div></div>
  ${["target", "entry", "stop"].map(level).join("")}<p class="soft">${t("hint")} <button class="link" id="reset">${t("reset")}</button></p></section>
  <section><div class="form"><label>${t("balance")}<input id="f-balance" inputmode="decimal" value="${cfg.balance}"></label><label>${t("ccy")}<select id="f-currency">${["USD", "EUR", "GBP", "AUD", "NZD", "CAD", "CHF", "JPY", "SGD", "HKD", "CNY"].map(c => `<option ${c === cfg.currency ? "selected" : ""}>${c}</option>`).join("")}</select></label><label>${t("risk")}<input id="f-risk" inputmode="decimal" value="${cfg.risk}"></label></div>
  <div id="out"></div><div class="save"><input id="f-note" aria-label="${t("note")}" placeholder="${t("note")}" maxlength="300" value="${h(d.note)}"><button class="btn main" id="save">${t("save")}</button></div></section>
  <section><div class="row"><h2>${t("why")}</h2><span class="soft num">RSI ${p.rsi}</span></div>${reasons(p)}${r.win == null ? "" : `<p class="soft">${t("past", { a: pct(r.win), b: r.n.toLocaleString("en-US") })}</p>`}</section></div>`;
  if (!host) host = Object.assign(document.createElement("div"), { className: "canvas" });
  host.setAttribute("role", "img"); host.setAttribute("aria-label", t("chartOf", { a: p.name }));
  $("#plot").prepend(host);
  graph ||= priceChart(host, { hover: legend, drag: dragTo, menu: openMenu, corner, drawn, pen: penState });
  graph.ink.magnet = cfg.magnet; candles(); penState(); open();
}

/* ---------- drawing tools ---------- */
const PENS = {
  move: '<path d="M4 2.3v10.4l2.8-2.6 1.7 3.7 1.8-.8-1.7-3.6h3.8z"/>',
  line: '<path d="M4.7 11.3l6.6-6.6"/><circle cx="3.6" cy="12.4" r="1.5"/><circle cx="12.4" cy="3.6" r="1.5"/>',
  ray: '<path d="M4.3 11.7l2.6-2.6M9.1 6.9l5-5"/><circle cx="3.2" cy="12.8" r="1.5"/><circle cx="8" cy="8" r="1.5"/>',
  level: '<path d="M1.5 8h4.9M9.6 8h4.9"/><circle cx="8" cy="8" r="1.5"/>',
  zone: '<path d="M4.9 4H13v6.6M11.1 12H3V5.5"/><circle cx="3" cy="4" r="1.5"/><circle cx="13" cy="12" r="1.5"/>',
  fib: '<path d="M4.6 2.8h9.9M1.5 6.3h13M1.5 9.7h13M1.5 13.2h9.9"/><circle cx="3" cy="2.8" r="1.5"/><circle cx="13" cy="13.2" r="1.5"/>',
  ruler: '<path d="M10.6 1.9l3.5 3.5-8.7 8.7-3.5-3.5zM8.4 4.1l1.5 1.5M6.2 6.3l1.5 1.5M4 8.5L5.5 10"/>',
  magnet: '<path d="M3 2.5v5.5a5 5 0 0 0 10 0V2.5h-3v5.5a2 2 0 0 1-4 0V2.5zM3 5.3h3M10 5.3h3"/>',
  trash: '<path d="M2.8 4.3h10.4M6.3 4.3V2.7h3.4v1.6M4.1 4.3l.7 9h6.400l.7-9M6.8 6.8v4M9.2 6.8v4"/>',
};
const penName = k => t("pen_" + k) + ({ line: "T", level: "H", fib: "F" }[k] ? ` (${/Mac/.test(navigator.platform) ? "⌥" : "Alt+"}${{ line: "T", level: "H", fib: "F" }[k]})` : "");
const penState = () => document.querySelectorAll("[data-pen]").forEach(b => { const k = b.dataset.pen; if (k !== "trash") b.setAttribute("aria-pressed", k === "magnet" ? graph.ink.magnet : k === (graph.ink.pen || "move")); });
function penClick(k) {
  if (k === "trash") graph.ink.erase();
  else if (k === "magnet") { cfg.magnet = graph.ink.magnet = !graph.ink.magnet; saveCfg(); penState(); }
  else graph.ink.use(k === "move" || k === graph.ink.pen ? null : k);
}
let saving = Promise.resolve(), toastTimer;
const save = (u, b) => { saving = saving.then(() => post(u, b)).catch(() => toast("notSaved")); };      // one after the other, so an older state never arrives last
const saveCfg = () => save("/api/settings", cfg);
function drawn(gone) { toast(gone && "erased", true); save("/api/drawings", { symbol: sel, items: graph.ink.sheet.items }); }
function toast(k, undo) {
  const m = $("#toast"); clearTimeout(toastTimer); if (!m) return;
  m.hidden = !k; m.innerHTML = k ? t(k) + (undo ? ` <button class="link" id="undo">${t("undo")}</button>` : "") : "";
  toastTimer = setTimeout(() => { m.hidden = true; }, 6000);
}
const corner = () => { const l = $("#leg"); return l ? [l.offsetLeft + l.offsetWidth, l.offsetTop + l.offsetHeight] : [0, 0]; };

/* What the inputs say, turned into lots, money and lines on the chart. */
function sized() {
  const p = cur(), d = drafts[sel], z = size(p, d), n = v => Math.round(v).toLocaleString("en-US"), ok = z.bad !== "badPlan", cash = ok && !z.bad;
  $("#out").innerHTML = z.bad ? `<p class="warn">${t(z.bad, { a: h(z.unknown) })}</p>` : `<div class="size"><b>${z.lots.toFixed(2)}</b><span>${t("lots")}</span><span class="end">${t("rr")} <b>${z.rr.toFixed(1)}</b></span></div><p class="soft">${t("sizeSub", { a: money(z.loss), b: money(z.win), c: pct(1 / (1 + z.rr)) })}</p>`;
  $("#save").disabled = !!z.bad;
  $("#d-stop").textContent = ok ? `${n(z.rp)} ${t("pips")}` : ""; $("#d-target").textContent = ok ? `${n(z.gp)} ${t("pips")}` : "";
  if (bars[sel + frame]) graph.plan({ entry: +d.entry, stop: +d.stop, target: +d.target, ok, atr: p.atr, pips: t("pips"), label: {
    target: t("target") + (ok ? ` +${n(z.gp)} ${t("pips")}` : "") + (cash ? ` · ${money(z.win)}` : ""), stop: t("stop") + (ok ? ` −${n(z.rp)} ${t("pips")}` : "") + (cash ? ` · −${money(z.loss)}` : ""),
    entry: t(d.side > 0 ? "buy" : "sell") + (cash ? ` ${z.lots.toFixed(2)} ${t("lots")}` : "") } });
}
function legend(b) {
  const rows = bars[sel + frame]?.bars, leg = $("#leg"); if (!rows?.length || !leg) return;
  const p = cur(), r = b || rows.at(-1), i = b ? rows.indexOf(b) : rows.length - 1, was = rows[i - 1]?.[4] ?? r[1], ch = r[4] - was, tone = ch < 0 ? "dn" : "up";
  leg.innerHTML = `<div>${["o", "hi", "lo", "c"].map((k, j) => `<span>${t(k)} <b class="${tone}">${px(p, r[j + 1])}</b></span>`).join("")}<b class="${tone}">${sgn(ch / was * 100)}%</b></div><div><span><i></i>${t("avg")} ${px(p, r[5])}</span><span><i class="area"></i>${t("band")}</span></div>`;
}
/* Draws whatever has been fetched so far. The zoom is only reset for a new pair or timeframe.
   fresh: also overwrite the box being typed in. */
function candles(fresh) {
  const p = cur(), d = drafts[sel], key = sel + frame, data = bars[key], rows = data?.bars;
  if (!d.own) Object.assign(d, defaults(p, d.side), { note: d.note });
  for (const k of ["entry", "stop", "target"]) if (fresh || document.activeElement !== $("#f-" + k)) $("#f-" + k).value = d[k];
  $("#now").textContent = px(p, p.price);
  $("#tv").href = `https://www.tradingview.com/chart/?symbol=${sel.replace("=X", "")}&interval=${FRAMES[frame]}`;
  say(rows && !rows.length ? "noBars" : "");
  graph.ink.sheet = sheet(sel);
  if (rows) {
    graph.bars(rows, dp(p), p.pip, frame !== "W");
    graph.levels([[data.resistance, "res"], [data.support, "sup"]].filter(x => x[0]).map(([v, k]) => ({ v, name: t(k) })));
    if (!shown) tell(`ready after ${Math.round(performance.now())} ms`);
    if (shown !== key) { shown = key; graph.fit(); }
  }
  sized(); legend();
}
async function load(live) {
  const s = sel, f = frame, kept = bars, r = await get(`/api/bars?symbol=${encodeURIComponent(s)}&frame=${f}${live ? "&live=1" : ""}`).catch(() => null);
  if (!r?.bars) return;
  if (r.bars.length || live) kept[s + f] = r;                // also when the user has moved on: they may come back
  if (s !== sel || f !== frame) return;
  if (r.price) cur().price = r.price;
  if (view === "week" && $("#plot")) candles();
}
async function open() {
  const key = sel + frame, here = () => key === sel + frame, waiting = () => !bars[key] && here();
  if (waiting()) await load();
  if (waiting()) { graph.clear(); say("loading"); }          // nothing cached: do not leave the last pair on screen
  else await new Promise(done => setTimeout(done, 250));      // no live price for pairs that are only leafed past
  if (here()) await load(true);
  if (waiting()) say("noBars");
}
const say = k => { const m = $("#msg"); if (m) m.textContent = k && t(k); };
/* A level changed on the chart, in the menu or with the arrow keys. */
function put(k, v) { const p = cur(), d = drafts[sel]; d[k] = px(p, v); d.own = true; $("#f-" + k).value = d[k]; sized(); }
function dragTo(k, v) {
  const p = cur(), d = drafts[sel], e = +d.entry, gap = p.pip, lo = Math.min(+d.stop, +d.target), hi = Math.max(+d.stop, +d.target);
  if (k === "entry") return put(k, Math.min(Math.max(v, lo + gap), hi - gap));
  put(k, (k === "stop") === (d.side > 0) ? Math.min(v, e - gap) : Math.max(v, e + gap));      // a stop cannot cross the entry
}
function openMenu(v, x, y, { fib, drawing }) {
  const p = cur(), d = drafts[sel], k = d.side * (v - d.entry) > 0 ? "target" : "stop", m = $("#menu");
  m.innerHTML = [k, "entry"].map(k => `<button role="menuitem" data-set="${k}" data-at="${v}">${t("setTo", { a: t(k).toLowerCase(), b: px(p, v) + (fib == null ? "" : ` (Fib ${fib})`) })}</button>`).join("") + (drawing ? `<button role="menuitem" data-pen="trash">${t("delOne")}</button>` : "");
  m.hidden = false; m.style.left = Math.min(x, host.clientWidth - m.offsetWidth - 4) + "px"; m.style.top = Math.min(y, host.clientHeight - m.offsetHeight - 4) + "px";
  m.firstChild.focus();
}
function setAt(k, v) {
  const d = drafts[sel], by = v - d.entry, inside = (v - d.stop) * (v - d.target) < 0;
  if (k === "entry" && !inside) for (const o of ["stop", "target"]) put(o, +d[o] + by);      // move the whole plan
  put(k, v);
}
function full(on) { document.body.classList.toggle("big", on); $("#big").setAttribute("aria-pressed", on); }
function pick(s) { sel = s; if (view !== "week") { view = "week"; render(); scrollTo(0, 0); } else { document.querySelectorAll(".pair").forEach(b => b.setAttribute("aria-pressed", b.dataset.p === s)); detail(); } }

/* ---------- all pairs ---------- */
function pairsView() {
  main.innerHTML = `<div class="wide" style="gap:18px"><header style="margin:0"><h1>${t("pairs")}</h1><p class="soft">${t("exoticNote")}</p></header><div class="tools"><input id="q" type="search" aria-label="${t("search")}" placeholder="${t("search")}" value="${h(q)}"><div class="seg">${["all", "major", "cross", "exotic"].map(g => `<button data-g="${g}" aria-pressed="${g === grp}">${t(g)}</button>`).join("")}</div></div><div class="scroll" id="tbl"></div></div>`;
  pairsTable();
}
function pairsTable() {
  const key = { name: p => p.name, chance: p => S.pairs.indexOf(p), run: p => p.dir * p.run, stretch: p => Math.abs(p.stretch), rsi: p => p.rsi }[sort[0]], n = q.toUpperCase().replace(/[^A-Z]/g, "");
  const ps = S.pairs.filter(p => (grp === "all" || p.group === grp) && p.symbol.includes(n)).sort((a, b) => (key(a) > key(b) ? 1 : key(a) < key(b) ? -1 : 0) * sort[1]);
  const th = (k, l) => `<th aria-sort="${sort[0] === k ? (sort[1] > 0 ? "ascending" : "descending") : "none"}"><button data-sort="${k}">${l}${sort[0] === k ? (sort[1] > 0 ? " ↑" : " ↓") : ""}</button></th>`;
  $("#tbl").innerHTML = !ps.length ? `<p class="soft">${t("noMatch")}</p>` : `<table><thead><tr>${th("name", t("pair"))}${th("chance", t("chance"))}${th("run", t("run"))}${th("stretch", t("stretch"))}${th("rsi", "RSI")}<th>${t("price")}</th></tr></thead><tbody>${ps.map(p => `<tr data-s="${h(p.symbol)}"><td><button class="link" style="color:inherit;text-decoration:none">${h(p.name)}</button></td><td>${rated(p) ? `${turn(p)} <b class="tag ${p.list}">${t("r_" + p.list)}</b>` : `<span class="soft">–</span>`}</td><td>${p.dir ? sgn(p.dir * p.run, 0) : "0"}</td><td>${sgn(p.stretch, 1)}</td><td>${p.rsi}</td><td>${px(p, p.price)}</td></tr>`).join("")}</tbody></table>`;
}

/* ---------- journal ---------- */
function journalView() {
  const c = J.filter(r => r.r != null), sum = c.reduce((a, r) => a + r.r, 0);
  main.innerHTML = `<div class="wide" style="gap:24px"><h1>${t("journal")}</h1>${!J.length ? `<p class="empty">${t("jEmpty")}</p>` : `${!c.length ? "" : `<div><div class="figs"><div><b>${c.length}</b>${t("jClosed")}</div><div><b>${pct(c.filter(r => r.r > 0).length / c.length)}</b>${t("jWin")}</div><div><b>${sgn(sum / c.length)}R</b>${t("jAvg")}</div><div><b>${sgn(sum, 1)}R</b>${t("jSum")}</div></div>${c.length < 30 ? `<p class="soft" style="margin-top:10px">${t("jFew")}</p>` : ""}</div>`}
  <div class="scroll"><table><thead><tr><th>${t("pair")}</th><th class="l">${t("opened")}</th><th>${t("entry")}</th><th>${t("stop")}</th><th>${t("target")}</th><th>${t("lots")}</th><th class="l">${t("result")}</th><th></th></tr></thead><tbody>${J.map(r => { const p = S.pairs.find(x => x.symbol === r.symbol) || { price: r.entry, pip: .0001 }; return `<tr><td>${h(r.name)} <span class="soft">${t(r.side > 0 ? "buy" : "sell")}</span>${r.note ? `<br><span class="soft" style="white-space:normal">${h(r.note)}</span>` : ""}</td><td class="l">${dayName(h(r.opened))}</td><td>${px(p, r.entry)}</td><td>${px(p, r.stop)}</td><td>${px(p, r.target)}</td><td>${r.lots.toFixed(2)}</td><td class="l">${t("st_" + r.status)}${r.r != null ? ` ${sgn(r.r)}R` : ""}</td><td><span class="acts">${asking === "c" + r.id ? `<input id="cp" aria-label="${t("price")}" inputmode="decimal" value="${px(p, p.price)}"><button class="link" data-close="${r.id}">${t("ok")}</button>` : r.status === "open" ? `<button class="link" data-ask="c${r.id}">${t("closeBtn")}</button>` : ""}${asking === "d" + r.id ? `<button class="link warn" data-del="${r.id}">${t("delSure")}</button>` : `<button class="link" data-ask="d${r.id}">${t("del")}</button>`}</span></td></tr>`; }).join("")}</tbody></table></div>`}</div>`;
}

/* ---------- evidence ---------- */
function evidenceView() {
  const e = S.evidence, r = e.rows, max = Math.max(...e.buckets.map(b => Math.abs(b.mean || 0)), .01), year = e.from.slice(0, 4);
  const rows = ["high", "medium", "low", "streak_only", "streak_exotic", "baseline"], win = v => v == null ? "–" : pct(v);
  main.innerHTML = `<div class="wide"><header style="margin:0"><h1>${t(r.streak_only.verdict !== "edge" && r.high.verdict === "edge" ? "eTitle" : "eTitle2")}</h1><p class="soft">${t("eSub", { a: year })}</p></header>
  <section><h2>${t("eRate")}</h2><p class="soft">${t("eRateSub")}</p><div class="scroll"><table><thead><tr><th>${t("signal")}</th><th>${t("winr")}</th><th>${t("net")} (ATR)</th><th>${t("sample")}</th><th>${t("tstat")}</th></tr></thead><tbody>${rows.map(k => [k, r[k]]).map(([k, x]) => `<tr><td>${RATED.includes(k) ? `<b class="tag ${k}">${t("s_" + k)}</b>` : t("s_" + k)}</td><td>${x.win == null ? "–" : pct(x.win, 1)}</td><td>${x.net == null ? "–" : sgn(x.net)}</td><td>${x.n.toLocaleString("en-US")}</td><td>${x.t == null ? "–" : sgn(x.t, 1)}</td></tr>`).join("")}</tbody></table></div><p class="soft" style="margin-top:8px">${t("tnote")}</p></section>
  <section><h2>${t("eEra")}</h2><p class="soft">${t("eEraSub")}</p><div class="scroll"><table><thead><tr><th>${t("era")}</th>${RATED.map(k => `<th>${t("r_" + k)}</th>`).join("")}</tr></thead><tbody>${e.eras.map(x => `<tr><td>${x.from}–${x.to === "9999" ? t("now") : x.to - 1}</td>${RATED.map(k => `<td>${win(x[k])}</td>`).join("")}</tr>`).join("")}</tbody></table></div></section>
  <section><h2>${t("eCurve")}</h2><p class="soft">${t("eCurveSub")}</p><p class="legend num" id="cleg" style="margin:10px 0"></p><svg id="curve" role="img" aria-label="${t("eCurve")}"></svg>
  <div class="scroll"><table style="margin-top:14px"><thead><tr><th></th><th>${t("sharpe")}</th><th>${t("yearly")}</th><th>${t("dd")}</th></tr></thead><tbody>${[["newRule", e.new_rule], ["oldRule", e.old_rule]].map(([k, x]) => `<tr><td>${t(k)}</td><td>${sgn(x.sharpe)}</td><td>${sgn(x.yearly, 1)}%</td><td>${sgn(x.drawdown, 0)}%</td></tr>`).join("")}</tbody></table></div></section>
  <section><h2>${t("eBuckets")}</h2><p class="soft">${t("eBucketsSub")}</p><div class="bars">${e.buckets.map(b => `<div class="${b.lo >= 2 ? "hot" : ""}"><span>${b.hi > 9 ? `${b.lo}+` : `${b.lo}–${b.hi}`} ATR</span><i><b style="width:${Math.max(0, b.mean || 0) / max * 100}%"></b></i><span class="num">${b.mean == null ? "–" : sgn(b.mean)}</span></div>`).join("")}</div></section>
  <section><h2>${t("eLimits")}</h2><ul>${["l1", "l0", "l2", "l3", "l4"].map(k => `<li>${t(k)}</li>`).join("")}</ul></section><p class="soft">Charts: TradingView Lightweight Charts™, © 2025 TradingView, Inc.</p></div>`;
  drawCurve();
}
function drawCurve() {
  const e = S.evidence, svg = $("#curve"); if (!svg) return;
  const ss = [{ name: t("newRule"), color: "var(--blue)", curve: e.new_rule.curve }, { name: t("oldRule"), color: "#8a8a8a", curve: e.old_rule.curve }];
  const leg = i => $("#cleg").innerHTML = (i == null ? "" : `<span>${dayName(ss[0].curve[i][0])}</span>`) + ss.map(s => `<span><i style="background:${s.color}"></i>${s.name}${i == null ? "" : ` ${sgn(s.curve[i][1], 1)}%`}</span>`).join("");
  leg(null); lineChart(svg, ss, leg);
}

/* ---------- events ---------- */
const go = v => { view = v; asking = null; document.body.classList.remove("big"); render(); scrollTo(0, 0); };
document.addEventListener("click", async e => {
  const b = e.target.closest("button,tr[data-s]"); if (!b) return; const d = b.dataset;
  if (d.v) go(d.v);
  else if (d.p) pick(d.p);
  else if (b.closest("tr[data-s]")) pick(b.closest("tr[data-s]").dataset.s);
  else if (d.side) { drafts[sel] = { ...defaults(cur(), +d.side), note: drafts[sel].note }; b.parentNode.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); candles(true); }
  else if (d.f) { frame = d.f; b.parentNode.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); candles(); open(); }
  else if (d.set) { $("#menu").hidden = true; setAt(d.set, +d.at); }
  else if (d.pen) { $("#menu").hidden = true; penClick(d.pen); }
  else if (b.id === "undo") graph.ink.undo();
  else if (b.id === "fit") graph.fit();
  else if (b.id === "big") full(!document.body.classList.contains("big"));
  else if (d.g) { grp = d.g; pairsView(); }
  else if (d.sort) { sort = [d.sort, sort[0] === d.sort ? -sort[1] : ["name", "chance"].includes(d.sort) ? 1 : -1]; pairsTable(); }
  else if (d.ask) { asking = d.ask; journalView(); $("#cp")?.select(); }
  else if (d.close) { try { J = await post("/api/journal", { action: "close", id: d.close, price: +$("#cp").value }); asking = null; render(); } catch { $("#cp").focus(); } }
  else if (d.del) { J = await post("/api/journal", { action: "delete", id: d.del }); asking = null; render(); }
  else if (b.id === "reset") { drafts[sel] = { ...defaults(cur(), drafts[sel].side), note: drafts[sel].note }; candles(true); }
  else if (b.id === "save") {
    const p = cur(), x = drafts[sel], z = size(p, x);
    b.disabled = true;
    try { J = await post("/api/journal", { action: "add", symbol: p.symbol, name: p.name, side: x.side, entry: +x.entry, stop: +x.stop, target: +x.target, lots: z.lots, note: x.note, why: p.list }); b.textContent = t("saved"); x.note = ""; $("#f-note").value = ""; shell(); } catch (err) { b.textContent = err.message; }
    setTimeout(() => { if (b.isConnected) { b.textContent = t("save"); b.disabled = false; } }, 1800);
  }
  else if (b.id === "scan") { await post("/api/scan"); st.scanning = true; shell(); tick(); }
  else if (b.id === "lang") { LANG = cfg.lang = LANG === "zh" ? "en" : "zh"; saveCfg(); render(); }
  else if (b.id === "upd") {
    const name = b.textContent;
    b.disabled = true; b.textContent = t("updating");
    const r = await post("/api/update-apply").catch(() => ({}));
    if (r.quit) return;                                          // Windows: the app closes now and the installer takes over
    if (!r.ok) { b.textContent = t("updFail"); await new Promise(done => setTimeout(done, 5000)); }
    b.textContent = name; b.disabled = false;
  }
});
document.addEventListener("input", e => {
  const k = e.target.id;
  if (k === "q") { q = e.target.value; return pairsTable(); }
  if (!k.startsWith("f-")) return; const f = k.slice(2), v = e.target.value.trim();
  if (f === "currency") cfg.currency = v; else if (f === "balance" || f === "risk") { if (+v > 0) cfg[f] = +v; } else drafts[sel][f] = v;
  if (["entry", "stop", "target"].includes(f)) drafts[sel].own = true;
  if (["currency", "balance", "risk"].includes(f)) saveCfg();
  if (f !== "note") sized();
});
document.addEventListener("pointerdown", e => { const m = $("#menu"); if (m && !m.contains(e.target)) m.hidden = true; }, true);
document.addEventListener("keydown", e => {
  const arrow = { ArrowUp: 1, ArrowDown: -1 }[e.key], k = /^f-(entry|stop|target)$/.exec(e.target.id)?.[1];
  if (arrow && k && +e.target.value > 0) { e.preventDefault(); return put(k, +e.target.value + arrow * cur().pip * (e.shiftKey ? 10 : 1)); }
  if (e.key === "Escape" && view === "week" && S) { if (!$("#menu").hidden) $("#menu").hidden = true; else if (!graph.ink.key(e)) full(false); return; }
  if (arrow && $("#menu")?.contains(e.target)) { e.preventDefault(); (arrow < 0 ? e.target.nextSibling : e.target.previousSibling)?.focus(); return; }
  if (/INPUT|SELECT/.test(e.target.tagName) || !S) return;
  if (view === "week" && graph.ink.key(e)) return e.preventDefault();
  if (e.metaKey || e.ctrlKey) return;
  if (e.key === "/") { e.preventDefault(); go("pairs"); $("#q").focus(); }
  if (view === "week" && arrow) { const l = listed(), i = l.findIndex(p => p.symbol === sel), n = l[i - arrow]; if (n) { e.preventDefault(); pick(n.symbol); document.querySelector(`.pair[data-p="${n.symbol}"]`)?.focus(); } }
});
let wide = 0; new ResizeObserver(() => { if (S && main.clientWidth !== wide) { wide = main.clientWidth; drawCurve(); } }).observe(main);

/* ---------- polling ---------- */
let timer;
async function tick() {
  clearTimeout(timer);
  try {
    st = await get("/api/status");
    if (st.stamp !== stamp) {
      const snap = await get("/api/snapshot");
      if (snap && snap.schema === 5) {
        stamp = st.stamp; S = snap; J = await get("/api/journal"); bars = {};
        const busy = /INPUT|SELECT/.test(document.activeElement?.tagName);
        for (const k in drafts) if (!drafts[k].own && !drafts[k].note && !(busy && k === sel)) delete drafts[k];      // plans being worked on survive a new scan
        if (busy) shell(); else render();
      }
    }
    if (S) shell(); else render();
  } catch { /* server restarting: try again */ }
  timer = setTimeout(tick, st.scanning || !S ? 1000 : 20000);
}
setInterval(() => { if (S && view === "week" && !document.hidden) load(true); }, 60000);
(async function start() {
  try {
    cfg = await get("/api/settings"); LANG = cfg.lang;
    for (const [s, items] of Object.entries(await get("/api/drawings"))) sheet(s).items = items;
  } catch { return setTimeout(start, 1000); }
  await tick();
  upd = await get("/api/update-check").catch(() => null); shell();
})();
