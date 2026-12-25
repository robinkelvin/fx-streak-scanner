"use strict";
/* The profit curve on the evidence page, as SVG at the element's real width. */
const NS = "http://www.w3.org/2000/svg";
const el = (n, a, txt) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; return e; };
const dayName = iso => new Date(iso + "T00:00Z").toLocaleDateString(LANG === "zh" ? "zh-CN" : "en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

function ticks(lo, hi, n) {
  const raw = (hi - lo) / n, p = 10 ** Math.floor(Math.log10(raw)), s = [1, 2, 5, 10].map(m => m * p).find(x => x >= raw * .75), out = [];
  for (let v = Math.ceil(lo / s) * s; v <= hi + s * 1e-6; v += s) out.push(v);
  return out;
}

/* series: [{name, color, curve: [[iso, value]]}], first one is the emphasis */
function lineChart(svg, series, onHover) {
  const W = svg.clientWidth, H = 260, L = 44, B = 22, w = W - L - 8, h = H - B;
  svg.replaceChildren(); svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.style.height = H + "px";
  const all = series.flatMap(s => s.curve.map(c => c[1])); let lo = Math.min(0, ...all), hi = Math.max(0, ...all); const pad = (hi - lo) * .06; lo -= pad; hi += pad;
  const n = series[0].curve.length, x = i => L + i / (n - 1) * w, y = v => (hi - v) / (hi - lo) * h;
  for (const v of ticks(lo, hi, 5)) { svg.append(el("line", { x1: L, x2: L + w, y1: y(v), y2: y(v), stroke: Math.abs(v) < 1e-9 ? "#666" : "#262626" })); svg.append(el("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end" }, v.toFixed(0))); }
  let last = -99; series[0].curve.forEach((c, i, a) => { if (i && c[0].slice(0, 4) !== a[i - 1][0].slice(0, 4) && x(i) - last > 70 && x(i) < L + w - 16) { svg.append(el("text", { x: x(i), y: H - 4, "text-anchor": "middle" }, c[0].slice(0, 4))); last = x(i); } });
  for (const s of [...series].reverse()) svg.append(el("polyline", { points: s.curve.map((c, i) => `${x(i)},${y(c[1])}`).join(" "), fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round" }));
  const cross = el("line", { y1: 0, y2: h, stroke: "#777", visibility: "hidden" }); svg.append(cross);
  svg.onpointermove = e => { const r = svg.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.round((e.clientX - r.left - L) / w * (n - 1)))); cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("visibility", "visible"); onHover(i); };
  svg.onpointerleave = () => { cross.setAttribute("visibility", "hidden"); onHover(null); };
}
