function fmtUsd(v) {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "--";
  const num = Number(v);
  const sign = num > 0 ? "+" : num < 0 ? "-" : "";
  return `${sign}$${Math.abs(num).toFixed(2)}`;
}

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function renderCurve(curve) {
  const svg = document.getElementById("pnl-chart");
  const SVG_NS = "http://www.w3.org/2000/svg";
  svg.replaceChildren();
  if (!Array.isArray(curve) || curve.length < 2) {
    const t = document.createElementNS(SVG_NS, "text");
    t.setAttribute("x", "20");
    t.setAttribute("y", "95");
    t.setAttribute("fill", "#8b949e");
    t.setAttribute("font-size", "12");
    t.textContent = "No closed trades yet";
    svg.appendChild(t);
    return;
  }
  const vals = curve.map(p => Number(p && p.cum) || 0);
  const min = Math.min(0, ...vals);
  const max = Math.max(0, ...vals);
  const span = max - min || 1;
  const w = 600, h = 180, pad = 16;
  const pts = vals.map((v, i) => {
    const x = pad + (i / (vals.length - 1)) * (w - 2 * pad);
    const y = h - pad - ((v - min) / span) * (h - 2 * pad);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
  const zeroY = (h - pad - ((0 - min) / span) * (h - 2 * pad)).toFixed(1);
  const color = vals[vals.length - 1] >= 0 ? "#3fb950" : "#f85149";

  const line = document.createElementNS(SVG_NS, "line");
  line.setAttribute("x1", String(pad));
  line.setAttribute("y1", zeroY);
  line.setAttribute("x2", String(w - pad));
  line.setAttribute("y2", zeroY);
  line.setAttribute("stroke", "#2d3748");
  line.setAttribute("stroke-dasharray", "4 4");

  const poly = document.createElementNS(SVG_NS, "polyline");
  poly.setAttribute("fill", "none");
  poly.setAttribute("stroke", color);
  poly.setAttribute("stroke-width", "2.5");
  poly.setAttribute("points", pts);

  svg.append(line, poly);
}

function render(d) {
  const k = d.kpis;
  const dot = document.getElementById("status-dot");
  dot.className = "dot " + (d.live && d.trade_allowed && !d.orb_error ? "ok" : "bad");

  document.getElementById("mode-badge").textContent = `${d.mode || "OFF"} · ${String(d.phase || "").toUpperCase()}`;
  document.getElementById("last-run").textContent = `Updated: ${d.updated_utc ?? "--"}`;

  document.getElementById("k-bal").textContent = `$${k.balance.toFixed(2)} / $${k.equity.toFixed(2)}`;
  const netEl = document.getElementById("k-net");
  netEl.textContent = fmtUsd(k.net_pnl);
  netEl.className = "k-val " + (k.net_pnl >= 0 ? "pos" : "neg");

  document.getElementById("k-wr").textContent = `${k.win_rate}% (${k.wins}W/${k.losses}L)`;
  document.getElementById("k-pf").textContent = k.profit_factor.toFixed(2);
  document.getElementById("k-gap").textContent = `$${k.to_target.toFixed(2)}`;
  document.getElementById("k-daily").textContent = k.room_daily !== null ? `$${k.room_daily.toFixed(2)}` : "--";
  document.getElementById("k-trail").textContent = `$${k.room_trailing.toFixed(2)}`;

  const consEl = document.getElementById("k-cons");
  consEl.textContent = k.best_day_pct !== null ? `${k.best_day_pct}% (${k.consistency_met ? "OK" : "NOT MET"})` : "--";
  consEl.className = "k-val " + (k.consistency_met ? "pos" : "warn");

  document.getElementById("floor-line").textContent =
    `Daily floor: ${k.daily_floor !== null ? "$" + k.daily_floor.toFixed(2) : "--"} · Trailing floor: $${k.trailing_floor.toFixed(2)}`;
  document.getElementById("best-day-sub").textContent = k.best_day ? `Best: ${k.best_day}` : "--";
  document.getElementById("sum-age").textContent = d.summary_age_s !== null ? `Summary age: ${d.summary_age_s}s` : "--";
  document.getElementById("trades-count").textContent = `${k.total_trades} closed`;

  renderCurve(d.curve);

  const daysBody = document.getElementById("days-body");
  const dailyRows = Array.isArray(d.daily_accra) ? d.daily_accra : [];
  if (dailyRows.length) {
    daysBody.replaceChildren(...dailyRows.map(r => {
      const tr = document.createElement("tr");
      tr.append(
        el("td", r.day ?? "--"),
        el("td", fmtUsd(r.pnl), r.pnl >= 0 ? "pos" : "neg")
      );
      return tr;
    }));
  } else {
    const tr = document.createElement("tr");
    const td = el("td", "No days logged");
    td.colSpan = 2;
    tr.appendChild(td);
    daysBody.replaceChildren(tr);
  }

  const pills = [
    `LIVE: ${d.live}`,
    `AutoTrading: ${d.trade_allowed}`,
    `KILL: ${d.kill_file}`,
    `london_orb: $20 risk`,
    `nas_overnight: ${d.strategies && d.strategies.nas_overnight && d.strategies.nas_overnight.armed ? "armed" : "idle"}`,
    `Error: ${d.orb_error || "none"}`,
  ];
  document.getElementById("health-pills").replaceChildren(
    ...pills.map(p => el("span", p, "pill"))
  );

  const rejBody = document.getElementById("rej-body");
  const rejRows = Array.isArray(d.rejections) ? d.rejections.slice(0, 5) : [];
  if (rejRows.length) {
    rejBody.replaceChildren(...rejRows.map(r => {
      const tr = document.createElement("tr");
      tr.append(
        el("td", r.symbol ?? "--"),
        el("td", Array.isArray(r.reasons) ? r.reasons.join(", ") : "")
      );
      return tr;
    }));
  } else {
    const tr = document.createElement("tr");
    const td = el("td", "None");
    td.colSpan = 2;
    tr.appendChild(td);
    rejBody.replaceChildren(tr);
  }

  const tradesBody = document.getElementById("trades-body");
  const tradeRows = Array.isArray(d.recent_trades) ? d.recent_trades : [];
  if (tradeRows.length) {
    tradesBody.replaceChildren(...tradeRows.map(t => {
      const tr = document.createElement("tr");
      tr.append(
        el("td", String(t.exit_utc || "").slice(0, 16).replace("T", " ")),
        el("td", t.symbol ?? "--"),
        el("td", t.side ?? "--"),
        el("td", t.variant ?? "--"),
        el("td", t.lots ?? "--"),
        el("td", fmtUsd(t.usd), t.usd >= 0 ? "pos" : "neg"),
        el("td", t.R ?? "--"),
        el("td", t.reason ?? "--")
      );
      return tr;
    }));
  } else {
    const tr = document.createElement("tr");
    const td = el("td", "No trades");
    td.colSpan = 8;
    tr.appendChild(td);
    tradesBody.replaceChildren(tr);
  }
}

async function load() {
  if (window.BG_DATA) { render(window.BG_DATA); return; }
  const res = await fetch("data/data.json?t=" + Date.now());
  render(await res.json());
}
document.getElementById("refresh-btn").addEventListener("click", () => location.reload());
load();
