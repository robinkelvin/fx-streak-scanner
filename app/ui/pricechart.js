"use strict";
/* The price chart: TradingView's open-source Lightweight Charts, with a trade plan drawn on
   it that can be dragged like TradingView's own long and short position tools, and the
   drawing tools of drawings.js as .ink.

   priceChart(el, on)   on.hover(bar | null), on.drag(key, price), on.menu(price, x, y, more),
                        on.corner(): right and bottom edge of what covers the top left corner
     .bars(rows, digits, pip, steps)   rows: [time, o, h, l, c, average, atr]; steps: the
                                  average only changes once a week (daily and 4-hour candles)
     .plan({entry, stop, target, label: {entry, stop, target}, ok, atr, pips})
     .levels([{v, name}])         support and resistance
     .fit()                       back to the latest candles at the normal size
     .clear() */
const UP = "#089981", DOWN = "#f23645", GREY = "#4a4a4a";
const PLAN = { target: UP, entry: GREY, stop: DOWN };

function priceChart(el, on) {
  const LC = LightweightCharts, font = getComputedStyle(document.body).fontFamily;
  const chart = LC.createChart(el, {
    autoSize: true,
    layout: { background: { color: "#121212" }, textColor: "#a6a6a6", fontSize: 12, fontFamily: font },
    grid: { vertLines: { color: "#1d1d1d" }, horzLines: { color: "#1d1d1d" } },
    crosshair: { mode: LC.CrosshairMode.Normal, vertLine: { labelBackgroundColor: GREY }, horzLine: { labelBackgroundColor: GREY } },
    rightPriceScale: { borderColor: "#2e2e2e", scaleMargins: { top: .1, bottom: .06 } },
    timeScale: { borderColor: "#2e2e2e", timeVisible: true, minBarSpacing: 1, tickMarkFormatter: axisDate },
    localization: { timeFormatter: dateText },
  });
  const avg = chart.addLineSeries({ color: "#338ced", lineWidth: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false,
    autoscaleInfoProvider: () => null });      // candles and plan decide the scale, not a far-away average
  const candles = chart.addCandlestickSeries({ upColor: UP, downColor: DOWN, wickUpColor: UP, wickDownColor: DOWN, borderVisible: false, lastValueVisible: false });
  const scale = chart.timeScale(), axis = chart.priceScale("right");

  let rows = [], times = [], pip = .0001, digits = 5, steps = false, plan = null, marks = [], pills = [], hot = null, grab = null, cursor = null, auto = true, lang = LANG, redraw = () => {};
  const keys = () => plan ? ["stop", "target", "entry"].filter(k => plan[k] > 0) : [];
  const yOf = v => candles.priceToCoordinate(v);
  const width = () => chart.paneSize().width, height = () => chart.paneSize().height;
  const nowX = () => { const x = scale.logicalToCoordinate(rows.length - 1); return x == null ? null : x + scale.options().barSpacing / 2; };
  const priceAt = y => { const v = candles.coordinateToPrice(y); return v == null ? null : +(Math.round(v / pip) * pip).toFixed(digits); };
  const ink = drawings({
    get rows() { return rows; }, get times() { return times; }, get pip() { return pip; },
    get unit() { return !steps ? 5 : typeof rows[0]?.[0] === "string" ? 1 : 1 / 6; },      // trading days per candle
    x: i => scale.logicalToCoordinate(i), index: x => scale.coordinateToLogical(x), y: yOf, price: priceAt, text: v => v.toFixed(digits),
    width, height, corner: on.corner, chip, redraw: () => redraw(),
  }, on);

  /* ---------- what is painted under and over the candles ---------- */
  function under({ context: g, mediaSize: { width: w } }) {
    const seen = scale.getVisibleLogicalRange(); if (!seen || !rows.length) return;
    const a = Math.max(0, Math.floor(seen.from) - 1), z = Math.min(rows.length - 1, Math.ceil(seen.to) + 1), top = [], low = [];
    for (let i = a; i <= z; i++) {
      const mid = rows[i][5], atr = rows[i][6]; if (!mid || !atr) continue;
      const x = scale.logicalToCoordinate(i);
      for (const [edge, v] of [[top, mid + 2 * atr], [low, mid - 2 * atr]]) { if (steps && edge.length) edge.push([x, edge.at(-1)[1]]); edge.push([x, yOf(v)]); }
    }
    g.fillStyle = "rgba(51,140,237,.08)"; g.beginPath(); [...top, ...low.reverse()].forEach(([x, y]) => g.lineTo(x, y)); g.fill();
    if (plan?.ok) {
      const x = Math.max(0, nowX()), e = yOf(plan.entry);
      for (const [k, c] of [["target", "rgba(8,153,129,.18)"], ["stop", "rgba(242,54,69,.18)"]]) { const y = yOf(plan[k]); g.fillStyle = c; g.fillRect(x, Math.min(e, y), Math.max(0, w - x), Math.abs(e - y)); }
    }
    ink.under(g);
    g.strokeStyle = "#6b6b6b"; g.lineWidth = 1; g.setLineDash([2, 4]);
    for (const m of marks) stroke(g, 0, w, Math.round(yOf(m.v)) + .5);
    g.setLineDash([]);
  }
  function over({ context: g, mediaSize: { width: w, height: tall } }) {
    pills = []; if (!rows.length) return;
    g.font = `12px ${font}`; g.textBaseline = "middle";
    ink.paint(g);
    const named = [...marks.map(m => ({ ...m, back: "rgba(43,43,43,.9)", ink: "#d0d0d0" })), ...ink.prices()].map(m => ({ ...m, y: yOf(m.v) })).filter(m => m.y > 0 && m.y < tall);
    const [cx, cy] = on.corner(), low = m => m.y > cy + 5;      // under the legend, or beside it
    for (const [list, x, top] of [[named.filter(low), 6, cy + 14], [named.filter(m => !low(m)), cx + 8, 12]]) for (const m of spread(list, top, tall - 12)) chip(g, m.name, x, m.y, m.back, m.ink);
    const x = Math.min(w, Math.max(0, nowX())), spots = places();
    for (const k of keys()) {
      const y = yOf(plan[k]); if (y == null || y < 0 || y > tall) continue;
      const crisp = Math.round(y) + .5;
      g.strokeStyle = k === "entry" ? "#bdbdbd" : PLAN[k]; g.lineWidth = hot === k || grab?.k === k ? 2 : 1;
      g.setLineDash([5, 4]); stroke(g, 0, x, crisp); g.setLineDash([]); stroke(g, x, w, crisp); g.lineWidth = 1;
    }
    for (const p of spots) if (plan?.[p.k]) pills.push({ ...p, x: chip(g, p.off + plan.label[p.k], -6, p.y, PLAN[p.k], "#fff", w) });
    if (cursor && plan?.ok && !grab && !ink.pen && !pills.some(p => Math.abs(p.y - cursor.y) < 24)) {      // how far the cursor is from the entry
      const v = candles.coordinateToPrice(cursor.y), d = Math.round((v - plan.entry) / pip);
      chip(g, `${d > 0 ? "+" : d < 0 ? "−" : ""}${Math.abs(d).toLocaleString("en-US")} ${plan.pips} · ${(Math.abs(v - plan.entry) / plan.atr).toFixed(1)} ATR`, -6, cursor.y, "rgba(43,43,43,.95)", "#efefef", w);
    }
  }
  /* A label; a negative x counts from the right edge. Returns its left side. */
  function chip(g, text, x, y, back, ink, w) {
    const wide = g.measureText(text).width + 16; if (x < 0) x += w - wide;
    g.fillStyle = back; g.beginPath(); box(g, x, y - 11, wide, 22, 4); g.fill(); g.fillStyle = ink; g.fillText(text, x + 8, y + .5);
    return x;
  }
  /* Every price on the axis: next to its line, but never on top of another one. Plan levels
     outside the view wait at the edge with an arrow, and can be dragged in from there. */
  function places() {
    const last = rows.at(-1), tall = height(), all = [...marks.map((m, i) => ({ k: i, v: m.v })), ...keys().map(k => ({ k, v: plan[k] }))];
    if (last && plan?.entry.toFixed(digits) !== last[4].toFixed(digits)) all.push({ k: "last", v: last[4] });
    return spread(all.map(p => { const y = yOf(p.v); return { ...p, y, off: y < 0 ? "↑ " : y > tall ? "↓ " : "" }; }).filter(p => p.y != null && (!p.off || PLAN[p.k])), 11, tall - 11);
  }
  const stroke = (g, x1, x2, y) => { g.beginPath(); g.moveTo(x1, y); g.lineTo(x2, y); g.stroke(); };
  const box = (g, x, y, w, h, r) => g.roundRect ? g.roundRect(x, y, w, h, r) : g.rect(x, y, w, h);
  const pane = (order, paint) => ({ zOrder: () => order, renderer: () => ({ draw: target => target.useMediaCoordinateSpace(paint) }) });
  const views = [pane("bottom", under), pane("top", over)];
  const backs = { 0: "#2b2b2b", 1: "#2b2b2b", last: "", ...PLAN }, rising = () => !(rows.at(-1)?.[4] < rows.at(-1)?.[1]);
  const tags = Object.keys(backs).map(k => { const mine = () => places().find(p => p.k == k); return { coordinate: () => -999, fixedCoordinate: () => mine()?.y, visible: () => !!mine(), text: () => mine()?.v.toFixed(digits) || "", textColor: () => "#fff", backColor: () => backs[k] || (rising() ? UP : DOWN) }; });

  candles.attachPrimitive({
    attached: p => { redraw = p.requestUpdate; },
    paneViews: () => views,
    priceAxisViews: () => tags,
    hitTest: (x, y) => { const s = !ink.pen && near(x, y) ? "ns-resize" : rows.length && ink.cursor(x, y); return s ? { cursorStyle: s, externalId: s, zOrder: "top" } : null; },
    /* Keep the plan in view, unless a level is so far off that the candles would be squashed. */
    autoscaleInfo: (from, to) => {
      const seen = rows.slice(Math.max(0, Math.floor(from)), Math.ceil(to) + 1); if (!seen.length || !plan) return null;
      let lo = Math.min(...seen.map(r => r[3])), hi = Math.max(...seen.map(r => r[2])); const room = (hi - lo) * .6 || plan.atr;
      const fit = keys().map(k => plan[k]).filter(v => v > lo - room && v < hi + room); lo = Math.min(lo, ...fit); hi = Math.max(hi, ...fit);
      return { priceRange: { minValue: lo, maxValue: hi } };
    },
  });

  /* ---------- dragging ---------- */
  function near(x, y, slop = 6) {
    if (x > width() || y > height()) return null;
    const label = pills.find(p => x >= p.x && Math.abs(p.y - y) <= 11); if (label) return label.k;
    let best = null, gap = slop;
    for (const k of keys()) { const d = Math.abs(yOf(plan[k]) - y); if (d < gap) { best = k; gap = d; } }
    return best;
  }
  /* A level of the plan follows the mouse, and catches on horizontal lines and Fibonacci levels. */
  function pull(k, y0) {
    const grip = pills.find(p => p.k === k)?.off ? 0 : yOf(plan[k]) - y0;
    return { k, move(x, y) { const v = ink.level(x, y + grip)?.v ?? priceAt(y + grip); if (v > 0) on.drag(k, v); }, drop() {} };
  }
  const at = e => { const r = el.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  const swallow = e => { if (grab) { e.stopPropagation(); if (e.cancelable) e.preventDefault(); } };
  el.addEventListener("pointerdown", e => {
    const [x, y] = at(e); if (e.button || grab || x > width() || y > height()) return;
    const k = !ink.pen && near(x, y, e.pointerType === "touch" ? 16 : 6);
    if (!(grab = k ? pull(k, y) : ink.press(x, y, e))) return;
    swallow(e); auto = axis.options().autoScale; axis.applyOptions({ autoScale: false });      // the scale must not run away under the cursor
    addEventListener("pointermove", move); addEventListener("pointerup", drop); addEventListener("pointercancel", drop);
  }, true);
  for (const name of ["mousedown", "touchstart"]) el.addEventListener(name, swallow, { capture: true, passive: false });
  const move = e => { if (!e.buttons) return drop(); grab.move(...at(e), e); };
  const drop = () => { const was = grab; grab = null; removeEventListener("pointermove", move); removeEventListener("pointerup", drop); removeEventListener("pointercancel", drop); axis.applyOptions({ autoScale: auto }); was.drop(); redraw(); };
  el.addEventListener("pointermove", e => {
    if (grab || !rows.length) return;
    const p = at(e), k = ink.pen ? null : near(...p); ink.hover(...p, e, !k);
    if (k !== hot) { hot = k; redraw(); }
  });
  el.addEventListener("pointerleave", () => { hot = null; if (!grab) ink.leave(); redraw(); });
  el.addEventListener("contextmenu", e => {
    e.preventDefault(); if (ink.pen) return ink.use(null);
    const [x, y] = at(e); if (x > width() || y > height() || !plan) return;
    const line = ink.level(x, y); on.menu(line?.v ?? priceAt(y), x, y, { fib: line?.f, drawing: ink.pick(x, y) });
  });
  chart.subscribeCrosshairMove(p => { cursor = p.point || null; on.hover(p.point && rows[p.logical] || null); });

  /* ---------- outside world ---------- */
  const bar = r => ({ time: chartTime(r[0]), open: r[1], high: r[2], low: r[3], close: r[4] });
  return {
    bars(next, d, size, weekly) {
      rows = next; pip = size; digits = d; steps = weekly;
      times = rows.map(r => typeof r[0] === "string" ? Date.parse(r[0] + "T00:00Z") / 1000 : r[0] + 10800);      // as dates at the broker, where a day ends at 5pm in New York
      for (const x of [avg, candles]) x.applyOptions({ priceFormat: { type: "price", precision: d, minMove: 10 ** -d } });      // the axis follows the first one
      candles.setData(rows.map(bar));
      avg.setData(rows.filter(r => r[5]).map(r => ({ time: chartTime(r[0]), value: r[5] })));
      avg.applyOptions({ lineType: steps ? LC.LineType.WithSteps : LC.LineType.Simple });
      if (LANG !== lang) { lang = LANG; chart.applyOptions({ localization: { locale: lang } }); }      // axis dates are cached
    },
    clear() { plan = null; marks = []; this.bars([], digits, pip, steps); },
    plan(p) { plan = p; redraw(); },
    levels(l) { marks = l; redraw(); },
    fit() {
      const space = rows.length && typeof rows[0][0] === "string" ? 8 : 6;
      scale.applyOptions({ barSpacing: space, rightOffset: Math.round(Math.min(210, Math.max(180, width() * .27)) / space) });
      scale.resetTimeScale(); axis.applyOptions({ autoScale: true });
    },
    ink, priceAt, yOf, chart,      // the last three for tests
  };
}

/* Moves labels ({y}) at least 22 px apart, inside lo..hi and as close to their own place as possible. */
function spread(list, lo, hi) {
  list.sort((a, b) => a.y - b.y).forEach(p => { p.y = Math.min(Math.max(p.y, lo), hi); });
  for (let n = 0; n < 12; n++) for (let i = 1; i < list.length; i++) { const d = (22 - list[i].y + list[i - 1].y) / 2; if (d > 0) { list[i - 1].y -= d; list[i].y += d; } }
  let edge = lo; for (const p of list) { p.y = Math.max(p.y, edge); edge = p.y + 22; }
  edge = hi; for (const p of [...list].reverse()) { p.y = Math.min(p.y, edge); edge = p.y - 22; }
  return list;
}

/* ---------- dates ---------- */
/* The library only knows UTC, so 4-hour candles are handed over shifted to the user's clock. */
const chartTime = v => typeof v === "number" ? v - new Date(v * 1000).getTimezoneOffset() * 60 : v;
const dateParts = (v, o) => new Date(typeof v === "string" ? v + "T00:00Z" : v * 1000).toLocaleString(LANG === "zh" ? "zh-CN" : "en-GB", { timeZone: "UTC", ...o });
const dateText = v => dateParts(v, { weekday: "short", day: "numeric", month: "short", year: "numeric", ...(typeof v === "number" && { hour: "2-digit", minute: "2-digit" }) });
const axisDate = (v, kind) => dateParts(v, [{ year: "numeric" }, { month: "short" }, { day: "numeric" }][kind] || { hour: "2-digit", minute: "2-digit" });
