"use strict";
/* Drawing on the chart: trend line, ray, horizontal line, rectangle, Fibonacci retracement
   and a ruler that leaves nothing behind. It works as on TradingView: click twice or drag
   once, then move a point, move the whole drawing, or delete it.

   A drawing is {kind, at: [[time, price], ...]}. Time is the start of the candle, so a line
   drawn on the weekly chart sits on the same candles in the daily one.

   drawings(see, on)   see: the chart's rows and coordinates (pricechart.js)
                       on.drawn(gone) after a change that must be saved; gone: it was a deletion
                       on.pen(kind | null) when another tool is picked up */
const POINTS = { line: 2, ray: 2, level: 1, zone: 2, fib: 2, ruler: 2 };
const FIB = [1, 0, .618, .5, .382, .786, .236];      // 1 where you start, 0 where you end; where labels would overlap, the first ones win
const INK = "#d9a441";

function drawings(see, on) {
  let sheet = { items: [], past: [] }, pen = null, magnet = true;
  let fresh = null, ghost = null, ruler = null, picked = null, hot = null;      // being drawn, where it would start, last measurement, selected, under the cursor

  /* ---------- time: candles have a number, drawings a date ---------- */
  const DAY = 86400;      // beyond the loaded candles, time is counted in trading days since Monday 5 January 1970
  const days = s => { const d = s / DAY - 4, w = Math.floor(d / 7); return w * 5 + Math.min(d - w * 7, 5); };
  const clock = n => (n + Math.floor(n / 5) * 2 + 4) * DAY;
  function index(time) {
    time += 3600;      // in winter 4-hour candles are an hour late on this clock
    const T = see.times, last = T.length - 1, from = i => i + Math.floor((days(time) - days(T[i])) / see.unit + 1e-6);
    if (time > T[last]) return from(last);
    if (time < T[0]) return from(0);
    let lo = 0, hi = last; while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (T[mid] <= time) lo = mid; else hi = mid - 1; }
    return lo;
  }
  const stamp = i => { const T = see.times, end = i < 0 ? 0 : T.length - 1; return T[i] ?? Math.round(clock(days(T[end]) + (i - end) * see.unit)); };
  const spot = ([s, v]) => [see.x(index(s)), see.y(v)];

  /* The point under the cursor. With the magnet on it sticks to a candle's open, high, low or
     close; holding Ctrl or ⌘ switches the magnet for that moment. */
  function point(x, y, e) {
    const i = see.index(x), r = see.rows[i]; let v = Math.max(see.price(y), see.pip), gap = 12;
    if (r && magnet !== (e.ctrlKey || e.metaKey)) for (const p of r.slice(1, 5)) { const d = Math.abs(see.y(p) - y); if (d < gap) { gap = d; v = p; } }
    return [stamp(i), v];
  }

  /* ---------- shape ---------- */
  /* The straight pieces of a drawing, to paint it and to find it: [x1, y1, x2, y2, price, Fibonacci level] */
  function pieces(d) {
    const w = see.width(), [a, b = a] = d.at, [ax, ay] = spot(a), [bx, by] = spot(b), flat = (x1, x2, v) => [x1, see.y(v), x2, see.y(v), v];
    if (d.kind === "level") return [flat(0, w, a[1])];
    if (d.kind === "fib") return [...FIB.map(f => [...flat(Math.min(ax, bx), Math.max(w, ax, bx), b[1] + (a[1] - b[1]) * f), f]), [ax, ay, bx, by]];
    if (d.kind === "ray") { const k = 1 + (Math.abs(ax) + Math.abs(ay) + w + see.height()) / (Math.hypot(bx - ax, by - ay) || 1); return [[ax, ay, ax + (bx - ax) * k, ay + (by - ay) * k]]; }
    return d.kind === "line" ? [[ax, ay, bx, by]] : [flat(ax, bx, a[1]), flat(ax, bx, b[1]), [ax, ay, ax, by], [bx, ay, bx, by]];
  }
  const grips = d => d.kind === "zone" ? [[0, 0], [1, 1], [0, 1], [1, 0]] : d.at.map((_, i) => [i, i]);      // which point gives the time and which the price
  const gripAt = (d, [i, j]) => [d.kind === "level" ? see.width() / 2 : spot(d.at[i])[0], see.y(d.at[j][1])];
  const away = (x, y, [x1, y1, x2, y2]) => { const dx = x2 - x1, dy = y2 - y1, u = Math.min(1, Math.max(0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(x1 + u * dx - x, y1 + u * dy - y); };
  function find(x, y, reach = 6) {
    for (const d of [picked, ...[...sheet.items].reverse()]) if (d) {
      const grip = grips(d).find(g => { const [gx, gy] = gripAt(d, g); return Math.hypot(gx - x, gy - y) < reach + 4; });
      if (grip || pieces(d).some(p => away(x, y, p) < reach)) return { d, grip };
    }
    return null;
  }

  /* ---------- painting ---------- */
  const shown = () => see.rows.length ? [...sheet.items, fresh, ruler].filter(Boolean) : [];
  function under(g) {
    for (const d of shown()) if (d.kind === "zone" || d.kind === "ruler") {
      const [[ax, ay], [bx, by]] = d.at.map(spot);
      g.fillStyle = d.kind === "zone" ? "rgba(217,164,65,.13)" : "rgba(255,255,255,.07)"; g.fillRect(ax, ay, bx - ax, by - ay);
    }
  }
  function paint(g) {
    const tall = see.height(), [cx, cy] = see.corner(), dot = ([x, y]) => { g.beginPath(); g.arc(x, y, 4.5, 0, 7); g.fillStyle = "#121212"; g.fill(); g.stroke(); };
    for (const d of shown()) {
      const live = d === picked || d === hot || d === fresh, list = pieces(d), said = [];
      g.strokeStyle = d.kind === "ruler" ? "#bdbdbd" : INK;
      for (const [x1, y1, x2, y2, , f] of list) {
        const crisp = y1 === y2 ? Math.round(y1) + .5 : null;
        g.lineWidth = live ? 2 : d.kind === "fib" ? 1 : 1.5; g.globalAlpha = f > 0 && f < 1 && !live ? .75 : 1;
        g.setLineDash(d.kind === "ruler" || d.kind === "fib" && f == null ? [4, 4] : []);
        g.beginPath(); g.moveTo(x1, crisp ?? y1); g.lineTo(x2, crisp ?? y2); g.stroke();
      }
      g.setLineDash([]); g.globalAlpha = 1; g.lineWidth = 1.5;
      for (const [x1, y, , , v, f] of list) if (f != null && y > 11 && y < tall - 11 && said.every(s => Math.abs(s - y) >= 20)) {
        said.push(y); const text = `${f}   ${see.text(v)}`, wide = g.measureText(text).width + 16;
        let x = Math.max(y < cy + 11 ? cx + 8 : 92, x1 - wide - 10); if (x < x1 + 10 && x + wide > x1 - 9) x = x1 + 10;      // clear of the legend, of support and resistance, and of the handle
        if (x + wide <= see.width()) see.chip(g, text, x, y, "rgba(18,18,18,.6)", "#d0d0d0");
      }
      if (live) grips(d).forEach(c => dot(gripAt(d, c)));
      if (d.kind === "ruler") reading(g, d);
    }
    if (pen && !fresh && ghost && see.rows.length) { g.strokeStyle = INK; g.lineWidth = 1.5; dot(spot(ghost)); }
  }
  function reading(g, { at: [a, b] }) {      // what the ruler says, on the side it was pulled to
    const [ax] = spot(a), [bx, by] = spot(b); if (Math.max(ax, bx) < 0 || Math.min(ax, bx) > see.width()) return;
    const d = b[1] - a[1], sign = d > 0 ? "+" : d < 0 ? "−" : "", atr = see.rows.at(-1)[6], n = index(b[0]) - index(a[0]);
    const text = [`${sign}${Math.abs(Math.round(d / see.pip)).toLocaleString("en-US")} ${t("pips")}`, atr && `${(Math.abs(d) / atr).toFixed(1)} ATR`, `${sign}${Math.abs(d / a[1] * 100).toFixed(2)}%`, t(Math.abs(n) === 1 ? "candle" : "candles", { a: Math.abs(n) })].filter(Boolean).join(" · ");
    const wide = g.measureText(text).width + 16, inside = (v, lo, hi) => Math.max(lo, Math.min(v, hi));
    see.chip(g, text, inside((ax + bx - wide) / 2, 6, see.width() - wide - 6), inside(by + (d > 0 ? -18 : 18), 14, see.height() - 14), "rgba(43,43,43,.95)", "#efefef");
  }

  /* ---------- changes ---------- */
  const now = () => JSON.stringify(sheet.items);
  function keep(was, gone) { sheet.past = [...sheet.past.slice(-49), was]; on.drawn(gone); see.redraw(); }
  function use(kind) { pen = kind; fresh = ghost = ruler = null; on.pen(pen); see.redraw(); }
  function select(d) { if (picked !== d) { picked = d; see.redraw(); } if (d) document.activeElement?.blur?.(); }      // or Delete would go to a text box
  function erase() {      // the selected drawing, or all of them
    if (!sheet.items.length) return;
    const was = now(); sheet.items = picked ? sheet.items.filter(d => d !== picked) : []; picked = hot = null; keep(was, true);
  }
  function undo() {
    if (fresh) return use(null);
    if (sheet.past.length) { sheet.items = JSON.parse(sheet.past.pop()); picked = hot = null; on.drawn(); see.redraw(); }
  }

  /* ---------- the mouse ---------- */
  /* A press on the chart. Returns what to do while the button is down, or null if the press
     has nothing to do with drawings and may move the chart. */
  function press(x, y, e) {
    if (!see.rows.length) return null;
    if (pen) return draw(x, y, e);
    ruler = null; const hit = find(x, y, e.pointerType === "touch" ? 16 : 6); select(hit?.d || null); see.redraw();
    if (!hit) return null;
    const { d } = hit, grip = hit.grip || d.kind === "level" && [0, 0], was = now(), from = d.at.map(([s, v]) => [index(s), v]), at = d.kind === "level" ? [x, see.y(d.at[0][1])] : grip && gripAt(d, grip), x0 = see.index(x), v0 = see.price(y); let moved = false;
    return {
      move(x2, y2, e) {
        if (!moved && Math.hypot(x2 - x, y2 - y) < 4) return; moved = true;
        if (grip) { const p = point(at[0] + x2 - x, at[1] + y2 - y, e); d.at[grip[0]][0] = p[0]; d.at[grip[1]][1] = p[1]; }
        else { const di = see.index(x2) - x0, dv = see.price(y2) - v0; if (from.every(([, v]) => v + dv > 0)) d.at = from.map(([i, v]) => [stamp(i + di), +see.text(v + dv)]); }
        see.redraw();
      },
      drop() { if (moved) keep(was); },
    };
  }
  function draw(x, y, e) {
    const p = point(x, y, e), second = !!fresh; let far = false;
    if (second) fresh.at[1] = p; else { ruler = null; fresh = { kind: pen, at: POINTS[pen] > 1 ? [p, [...p]] : [p] }; }
    if (second || POINTS[pen] === 1) done(); else see.redraw();
    return { move(x2, y2, e) { if (!fresh || second) return; far ||= Math.hypot(x2 - x, y2 - y) > 8; fresh.at[1] = point(x2, y2, e); see.redraw(); }, drop() { if (far) done(); } };
  }
  function done() {
    const d = fresh, [a, b] = d.at; if (b && a[0] === b[0] && a[1] === b[1]) return;      // twice the same spot is not a line
    use(null);
    if (d.kind === "ruler") ruler = d; else { const was = now(); sheet.items.push(d); select(d); keep(was); }
  }
  function hover(x, y, e, free) {      // free: no line of the trade plan is under the cursor
    if (pen) { if (fresh) fresh.at[1] = point(x, y, e); else ghost = point(x, y, e); return see.redraw(); }
    const d = free && find(x, y)?.d || null; if (d !== hot) { hot = d; see.redraw(); }
  }
  /* The price of the horizontal line under the cursor, so a stop or target can be put exactly on it. */
  function level(x, y) {
    let best = null, gap = 6;
    for (const d of sheet.items) for (const p of pieces(d)) if (p[4] && away(x, y, p) < gap) { gap = away(x, y, p); best = { v: p[4], f: p[5] }; }
    return best;
  }
  function key(e) {
    const kind = e.altKey && { KeyT: "line", KeyH: "level", KeyF: "fib" }[e.code];
    if (kind) use(kind);
    else if ((e.metaKey || e.ctrlKey) && !e.shiftKey && e.key.toLowerCase() === "z") undo();
    else if (/^(Delete|Backspace)$/.test(e.key) && picked) erase();
    else if (e.key === "Escape" && (pen || picked || ruler)) { picked = null; use(null); }
    else return false;
    return true;
  }
  return {
    under, paint, press, hover, level, key, use, erase, undo,
    pick(x, y) { const d = find(x, y)?.d || null; select(d); return d; },
    prices: () => sheet.items.filter(d => d.kind === "level").map(d => ({ v: d.at[0][1], name: see.text(d.at[0][1]), back: INK, ink: "#121212" })),
    cursor: (x, y) => pen ? "crosshair" : find(x, y) ? "pointer" : null,
    leave() { hot = ghost = null; see.redraw(); },
    get pen() { return pen; },
    get magnet() { return magnet; }, set magnet(v) { magnet = v; },
    get sheet() { return sheet; }, set sheet(s) { if (s !== sheet) { sheet = s; picked = hot = null; use(null); } },
  };
}
