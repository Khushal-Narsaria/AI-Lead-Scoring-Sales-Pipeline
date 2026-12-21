(function () {
  const D = window.DATA;
  const C = ["#0b8a78", "#12a594", "#f08c00", "#d6336c", "#7048e8", "#495057"];
  const NS = "http://www.w3.org/2000/svg";
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = (v, f) => {
    if (v === null || v === undefined || v === "") return "";
    if (typeof v !== "number") return String(v);
    if (f === "pct") return (v * 100).toFixed(1) + "%";
    if (f === "inr") return "₹" + (Math.abs(v) >= 1e7 ? (v / 1e7).toFixed(2) + " Cr" : Math.abs(v) >= 1e5 ? (v / 1e5).toFixed(1) + " L" : Math.round(v).toLocaleString("en-IN"));
    if (f === "int") return Math.round(v).toLocaleString("en-IN");
    if (Number.isInteger(v)) return v.toLocaleString("en-IN");
    return v.toFixed(Math.abs(v) < 10 ? 2 : 1);
  };
  const el = (tag, attrs, parent) => {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  };
  const txt = (parent, x, y, s, a) => { const t = el("text", Object.assign({ x, y }, a || {}), parent); t.textContent = s; return t; };
  const nice = (m) => { if (m <= 0) return 1; const p = Math.pow(10, Math.floor(Math.log10(m))); const n = m / p; return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p; };
  const legend = (card, names) => {
    if (!names || names.length < 2) return;
    const l = document.createElement("div"); l.className = "legend";
    l.innerHTML = names.map((n, i) => `<span><i style="background:${C[i % C.length]}"></i>${esc(n)}</span>`).join("");
    card.appendChild(l);
  };

  function bar(card, s) {
    const W = s.span === 2 ? 1120 : 560, H = s.height || 240, L = 46, B = 46, T = 14, R = 8;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%" }, card);
    const series = s.series, n = s.labels.length;
    const raw = Math.max(...series.flatMap((x) => x.values));
    const max = s.format === "pct" && raw <= 1 && raw > 0.5 ? 1 : nice(raw * 1.08);
    for (let i = 0; i <= 4; i++) {
      const y = T + (H - T - B) * (1 - i / 4);
      el("line", { x1: L, x2: W - R, y1: y, y2: y, stroke: "#eef0f3" }, svg);
      txt(svg, L - 6, y + 4, fmt((max * i) / 4, s.format === "pct" ? "pct" : s.format), { "text-anchor": "end" });
    }
    const gw = (W - L - R) / n, bw = Math.min(38, (gw * 0.75) / series.length);
    s.labels.forEach((lab, i) => {
      series.forEach((ser, j) => {
        const v = ser.values[i], h = ((H - T - B) * v) / max;
        const x = L + gw * i + (gw - bw * series.length) / 2 + j * bw;
        el("rect", { x, y: H - B - h, width: bw - 2, height: Math.max(h, 0), rx: 2, fill: ser.color || C[j % C.length] }, svg);
        if (series.length === 1) txt(svg, x + bw / 2 - 1, H - B - h - 4, fmt(v, s.format), { "text-anchor": "middle", class: "val" });
      });
      const t = txt(svg, L + gw * i + gw / 2, H - B + 14, lab, { "text-anchor": n > 8 ? "end" : "middle" });
      if (n > 8) t.setAttribute("transform", `rotate(-35 ${L + gw * i + gw / 2} ${H - B + 14})`);
    });
    legend(card, series.map((x) => x.name));
  }

  function hbar(card, s) {
    const rowH = 24, W = s.span === 2 ? 1120 : 560, L = s.labelWidth || 170, R = s.extra ? 150 : 70, H = s.labels.length * rowH + 8;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%" }, card);
    const max = Math.max(...s.values) || 1;
    s.labels.forEach((lab, i) => {
      const y = 4 + i * rowH, w = ((W - L - R) * s.values[i]) / max;
      txt(svg, L - 8, y + 15, lab, { "text-anchor": "end" });
      el("rect", { x: L, y: y + 3, width: Math.max(w, 1), height: rowH - 8, rx: 3, fill: (s.colors && s.colors[i]) || C[0] }, svg);
      txt(svg, L + w + 6, y + 15, fmt(s.values[i], s.format) + (s.extra ? "  " + s.extra[i] : ""), { class: "val" });
    });
  }

  function line(card, s) {
    const W = s.span === 2 ? 1120 : 560, H = s.height || 240, L = 50, B = 36, T = 12, R = 10;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%" }, card);
    const all = s.series.flatMap((x) => x.values.filter((v) => v !== null));
    const lo = s.zero === false ? Math.min(...all) * 0.95 : 0, hi = s.format === "pct" && Math.max(...all) <= 1 && Math.max(...all) > 0.5 ? 1 : nice(Math.max(...all) * 1.05);
    const n = s.labels.length, X = (i) => L + ((W - L - R) * i) / Math.max(n - 1, 1), Y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
    for (let i = 0; i <= 4; i++) {
      const v = lo + ((hi - lo) * i) / 4;
      el("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "#eef0f3" }, svg);
      txt(svg, L - 6, Y(v) + 4, fmt(v, s.format), { "text-anchor": "end" });
    }
    const step = Math.ceil(n / 10);
    s.labels.forEach((lab, i) => { if (i % step === 0 || i === n - 1) txt(svg, X(i), H - B + 16, lab, { "text-anchor": "middle" }); });
    if (s.band) {
      const pts = s.band.upper.map((v, i) => (v === null ? null : [X(i), Y(v)])).filter(Boolean);
      const low = s.band.lower.map((v, i) => (v === null ? null : [X(i), Y(v)])).filter(Boolean).reverse();
      el("path", { d: "M" + pts.concat(low).map((p) => p.join(",")).join("L") + "Z", fill: "#0b8a78", opacity: 0.12 }, svg);
    }
    s.series.forEach((ser, j) => {
      let d = "", pen = false;
      ser.values.forEach((v, i) => { if (v === null) { pen = false; return; } d += (pen ? "L" : "M") + X(i) + "," + Y(v); pen = true; });
      el("path", { d, fill: "none", stroke: ser.color || C[j % C.length], "stroke-width": 2, "stroke-dasharray": ser.dash ? "5 4" : "" }, svg);
    });
    legend(card, s.series.map((x) => x.name));
  }

  function scatter(card, s) {
    const W = s.span === 2 ? 1120 : 560, H = s.height || 300, L = 50, B = 40, T = 12, R = 12;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%" }, card);
    const xs = s.points.map((p) => p.x), ys = s.points.map((p) => p.y);
    const x0 = s.xmin ?? Math.min(...xs), x1 = s.xmax ?? Math.max(...xs), y0 = s.ymin ?? Math.min(...ys), y1 = s.ymax ?? Math.max(...ys);
    const X = (v) => L + ((W - L - R) * (v - x0)) / (x1 - x0 || 1), Y = (v) => T + (H - T - B) * (1 - (v - y0) / (y1 - y0 || 1));
    if (s.quadrants) {
      el("line", { x1: X(s.quadrants.x), x2: X(s.quadrants.x), y1: T, y2: H - B, stroke: "#c9ced6", "stroke-dasharray": "4 4" }, svg);
      el("line", { x1: L, x2: W - R, y1: Y(s.quadrants.y), y2: Y(s.quadrants.y), stroke: "#c9ced6", "stroke-dasharray": "4 4" }, svg);
      (s.quadrants.names || []).forEach((q, i) => txt(svg, i % 2 ? W - R - 4 : L + 4, i < 2 ? T + 12 : H - B - 6, q, { "text-anchor": i % 2 ? "end" : "start", class: "val" }));
    }
    el("line", { x1: L, x2: W - R, y1: H - B, y2: H - B, stroke: "#d0d5dd" }, svg);
    el("line", { x1: L, x2: L, y1: T, y2: H - B, stroke: "#d0d5dd" }, svg);
    for (let i = 0; i <= 4; i++) {
      txt(svg, L - 6, Y(y0 + ((y1 - y0) * i) / 4) + 4, fmt(y0 + ((y1 - y0) * i) / 4, s.yformat), { "text-anchor": "end" });
      txt(svg, X(x0 + ((x1 - x0) * i) / 4), H - B + 15, fmt(x0 + ((x1 - x0) * i) / 4, s.xformat), { "text-anchor": "middle" });
    }
    txt(svg, (L + W) / 2, H - 4, s.xlabel || "", { "text-anchor": "middle" });
    const groups = [...new Set(s.points.map((p) => p.g))];
    s.points.forEach((p) => {
      el("circle", { cx: X(p.x), cy: Y(p.y), r: p.r || 3.2, fill: C[groups.indexOf(p.g) % C.length], opacity: 0.7 }, svg);
      if (p.label) txt(svg, X(p.x) + 5, Y(p.y) - 4, p.label, { class: "val" });
    });
    legend(card, groups);
  }

  function table(card, s) {
    const wrap = document.createElement("div"); wrap.style.overflowX = "auto";
    const head = s.columns.map((c) => `<th${c.num ? ' style="text-align:right"' : ""}>${esc(c.label)}</th>`).join("");
    const body = s.rows.map((r) => "<tr>" + s.columns.map((c) => {
      const v = r[c.key];
      if (c.badge) return `<td><span class="badge b-${esc(String(v).toLowerCase().replace(/[^a-z]/g, ""))}">${esc(v)}</span></td>`;
      return `<td${c.num ? ' class="num"' : ""}>${esc(fmt(v, c.format))}</td>`;
    }).join("") + "</tr>").join("");
    wrap.innerHTML = `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
    const bar = document.createElement("div");
    bar.className = "search";
    const input = document.createElement("input");
    input.type = "search";
    input.placeholder = "Filter rows…";
    input.setAttribute("aria-label","Filter "+s.title);
    const count = document.createElement("output");
    count.setAttribute("aria-live","polite");
    const rows = Array.from(wrap.querySelectorAll("tbody tr"));
    function filter() {
      const query = input.value.trim().toLocaleLowerCase();
      let found = 0;
      rows.forEach(row => {
        const match = Array.from(row.cells).some(cell => cell.textContent.toLocaleLowerCase().includes(query));
        row.hidden = !match;
        if (match) found++;
      });
      count.textContent = found + " of " + rows.length + " rows";
    }
    input.addEventListener("input",filter);
    filter();
    bar.append(input,count);
    card.append(bar,wrap);
  }

  function cards(card, s) {
    const g = document.createElement("div"); g.className = "cards";
    g.innerHTML = s.items.map((it) => `<div class="note"><b>${esc(it.title)}</b>${it.meta ? `<div class="meta">${esc(it.meta)}</div>` : ""}${it.text ? `<div>${esc(it.text)}</div>` : ""}${it.bullets ? "<ul>" + it.bullets.map((b) => `<li>${esc(b)}</li>`).join("") + "</ul>" : ""}</div>`).join("");
    card.appendChild(g);
  }

  const R = { bar, hbar, line, scatter, table, cards };
  document.title = "Lead scoring and pipeline";
  document.getElementById("top").innerHTML = "<div class=\"mast\"><b>Sales operations</b><a href=\"#grid\">Explore reports ↓</a></div><h1>Lead scoring and pipeline</h1><p>Review open leads, compare model performance and follow revenue by source. Synthetic CRM data in INR.</p><nav aria-label=\"Report sections\"><a href=\"#gains\">Model quality</a><a href=\"#bands\">Conversion</a><a href=\"#roi\">Campaign ROI</a><a href=\"#hot\">Call list</a></nav>";
  document.getElementById("kpis").innerHTML = (D.kpis || []).map((k) => `<div class="kpi"><div class="l">${esc(k.label)}</div><div class="v">${esc(k.value)}</div><div class="n">${esc(k.note || "")}</div></div>`).join("");
  const grid = document.getElementById("grid");
  D.sections.forEach((s, i) => {
    const card = document.createElement("div");
    card.className = "card" + (s.span === 2 ? " span2" : "");
    card.id = s.id || "s" + i;
    card.innerHTML = `<h2>${esc(s.title)}</h2>${s.sub ? `<div class="sub">${esc(s.sub)}</div>` : ""}`;
    grid.appendChild(card);
    R[s.type](card, s);
    const plot = card.querySelector("svg");
    if (plot) {
      const frame = document.createElement("div");
      frame.className = "plot";
      frame.tabIndex = 0;
      plot.setAttribute("role","img");
      plot.setAttribute("aria-label",s.title);
      plot.before(frame);
      frame.appendChild(plot);
    }
  });
  document.getElementById("foot").textContent = D.footer || "";
})();
