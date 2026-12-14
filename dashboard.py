"""Generate an interactive HTML drawdown dashboard from IndexDrawdownReport items."""

from __future__ import annotations

from dataclasses import asdict
import html
import json
from pathlib import Path
from typing import Any


def write_dashboard(
    reports: list[Any],
    output_path: Path,
    is_demo: bool = False,
) -> Path:
    """Render IndexDrawdownReport items into a standalone interactive HTML file."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    serialized_reports: list[dict[str, Any]] = []
    for r in reports:
        if hasattr(r, "__dataclass_fields__"):
            d = asdict(r)
            bars = d.get("bars") or []
            d["bars"] = [
                {
                    "date": b.get("date"),
                    "open": b.get("open"),
                    "high": b.get("high"),
                    "low": b.get("low"),
                    "close": b.get("close"),
                    "running_close_ath": b.get("running_close_ath"),
                    "drawdown_pct": b.get("drawdown_pct"),
                }
                for b in bars
            ]
            serialized_reports.append(d)
        elif isinstance(r, dict):
            serialized_reports.append(r)

    payload_json = json.dumps(serialized_reports, ensure_ascii=False)
    demo_badge = " · Demo Sample" if is_demo else ""
    page_title = html.escape(f"Nasdaq Drawdown Dashboard{demo_badge}")

    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{page_title}</title>
  <style>
    :root {{
      --bg: #0b1020;
      --panel: #131b2e;
      --panel-2: #19243d;
      --text: #e6edf7;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --pos: #22c55e;
      --neg: #ef4444;
      --warn: #f59e0b;
      --border: rgba(148, 163, 184, 0.18);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 24px;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
    }}
    .container {{ max-width: 1280px; margin: 0 auto; }}
    .header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 20px;
    }}
    .title {{ font-size: 22px; font-weight: 700; margin: 0; }}
    .tabs {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    .tab-btn {{
      background: var(--panel);
      color: var(--muted);
      border: 1px solid var(--border);
      padding: 8px 14px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 14px;
    }}
    .tab-btn.active {{
      background: var(--accent);
      color: #06101e;
      font-weight: 600;
      border-color: transparent;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
    }}
    .card-label {{ color: var(--muted); font-size: 13px; margin-bottom: 6px; }}
    .card-val {{ font-size: 22px; font-weight: 700; }}
    .card-sub {{ color: var(--muted); font-size: 12px; margin-top: 6px; }}
    .pos {{ color: var(--pos); }}
    .neg {{ color: var(--neg); }}
    .chart-box {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
      margin-bottom: 18px;
    }}
    .chart-title {{ font-size: 15px; font-weight: 600; margin: 0 0 10px 0; }}
    canvas {{ width: 100%; height: 320px; display: block; }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{
      padding: 10px 12px;
      border-bottom: 1px solid var(--border);
      text-align: left;
      white-space: nowrap;
    }}
    th {{ color: var(--muted); font-weight: 600; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div>
        <h1 class="title" id="index-heading">Nasdaq Drawdown Dashboard{demo_badge}</h1>
        <div class="card-sub" id="meta-line">加载中...</div>
      </div>
      <div class="tabs" id="symbol-tabs"></div>
    </div>

    <div class="grid" id="kpi-grid"></div>

    <div class="chart-box">
      <h2 class="chart-title">收盘点位与历史收盘高点回撤曲线（%）</h2>
      <canvas id="dd-canvas" width="1200" height="320"></canvas>
    </div>

    <div class="card">
      <h2 class="chart-title">区间表现与阶段回撤</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>时间窗口</th>
              <th>区间涨跌</th>
              <th>区间最高</th>
              <th>区间最低</th>
              <th>距区间高点回撤</th>
            </tr>
          </thead>
          <tbody id="period-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>

  <script>
    const REPORTS = {payload_json};
    let activeIdx = 0;

    function fmtNum(v, dec = 2) {{
      if (v === null || v === undefined || Number.isNaN(Number(v))) return "N/A";
      return Number(v).toLocaleString("en-US", {{ minimumFractionDigits: dec, maximumFractionDigits: dec }});
    }}

    function fmtPct(v) {{
      if (v === null || v === undefined || Number.isNaN(Number(v))) return "N/A";
      const n = Number(v);
      return `${{n >= 0 ? "+" : ""}}${{n.toFixed(2)}}%`;
    }}

    function drawChart(bars) {{
      const canvas = document.getElementById("dd-canvas");
      const ctx = canvas.getContext("2d");
      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);
      if (!bars || bars.length < 2) return;

      const pad = {{ left: 56, right: 20, top: 18, bottom: 28 }};
      const plotW = w - pad.left - pad.right;
      const plotH = h - pad.top - pad.bottom;

      const dds = bars.map(b => Number(b.drawdown_pct || 0));
      const minDd = Math.min(-5, ...dds);
      const maxDd = 0;

      ctx.strokeStyle = "rgba(148, 163, 184, 0.16)";
      ctx.lineWidth = 1;
      for (let i = 0; i <= 4; i++) {{
        const ratio = i / 4;
        const y = pad.top + ratio * plotH;
        ctx.beginPath();
        ctx.moveTo(pad.left, y);
        ctx.lineTo(w - pad.right, y);
        ctx.stroke();
        const labelVal = (maxDd + ratio * (minDd - maxDd)).toFixed(1) + "%";
        ctx.fillStyle = "#94a3b8";
        ctx.font = "12px monospace";
        ctx.fillText(labelVal, 6, y + 4);
      }}

      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 2;
      ctx.beginPath();
      bars.forEach((b, i) => {{
        const x = pad.left + (i / (bars.length - 1)) * plotW;
        const val = Number(b.drawdown_pct || 0);
        const y = pad.top + ((maxDd - val) / (maxDd - minDd)) * plotH;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }});
      ctx.stroke();

      ctx.fillStyle = "#94a3b8";
      ctx.font = "12px monospace";
      ctx.fillText(bars[0].date || "", pad.left, h - 8);
      const lastDate = bars[bars.length - 1].date || "";
      ctx.fillText(lastDate, w - pad.right - ctx.measureText(lastDate).width, h - 8);
    }}

    function renderReport(idx) {{
      activeIdx = idx;
      document.querySelectorAll(".tab-btn").forEach((btn, i) => {{
        btn.classList.toggle("active", i === idx);
      }});
      const r = REPORTS[idx];
      if (!r) return;

      document.getElementById("index-heading").textContent = `${{r.name}} (${{r.symbol}}) · ${{r.regime_label}}`;
      document.getElementById("meta-line").textContent =
        `行情时间: ${{r.market_time_utc}} | 粒度: ${{r.data_granularity}} | 交易日数: ${{(r.bars || []).length}}`;

      const chgCls = (r.daily_change_pct ?? 0) >= 0 ? "pos" : "neg";
      const athInt = r.intraday_ath || {{}};
      const athCls = r.closing_ath || {{}};
      const w52h = r.week_52_high || {{}};

      const kpis = [
        {{
          label: "当前点位",
          val: `${{fmtNum(r.current_price)}} ${{r.currency || "USD"}}`,
          sub: `日涨跌: <span class="${{chgCls}}">${{fmtPct(r.daily_change_pct)}} (${{fmtNum(r.daily_change_points)}})</span>`,
          cls: ""
        }},
        {{
          label: "距历史最高点(盘中)",
          val: fmtPct(athInt.drawdown_pct),
          sub: `高点 ${{fmtNum(athInt.peak_price)}} (${{athInt.peak_date || "N/A"}}) · 回本需涨 +${{fmtNum(athInt.recovery_needed_pct)}}%`,
          cls: "neg"
        }},
        {{
          label: "距历史最高点(收盘)",
          val: fmtPct(athCls.drawdown_pct),
          sub: `高点 ${{fmtNum(athCls.peak_price)}} (${{athCls.peak_date || "N/A"}}) · 回本需涨 +${{fmtNum(athCls.recovery_needed_pct)}}%`,
          cls: "neg"
        }},
        {{
          label: "距52周高点 / 区间位置",
          val: fmtPct(w52h.drawdown_pct),
          sub: `52周位置 ${{fmtNum(r.week_52_position_pct, 1)}}% · 低点反弹 +${{fmtNum(r.rebound_from_52w_low_pct)}}%`,
          cls: (w52h.drawdown_pct ?? 0) >= 0 ? "pos" : "neg"
        }}
      ];

      document.getElementById("kpi-grid").innerHTML = kpis.map(k => `
        <div class="card">
          <div class="card-label">${{k.label}}</div>
          <div class="card-val ${{k.cls}}">${{k.val}}</div>
          <div class="card-sub">${{k.sub}}</div>
        </div>
      `).join("");

      const tbody = document.getElementById("period-tbody");
      const periods = r.period_metrics || [];
      tbody.innerHTML = periods.map(p => {{
        const rCls = (p.return_pct ?? 0) >= 0 ? "pos" : "neg";
        return `
          <tr>
            <td>${{p.label}} (${{p.code}})</td>
            <td class="${{rCls}}">${{fmtPct(p.return_pct)}}</td>
            <td>${{fmtNum(p.period_high)}}</td>
            <td>${{fmtNum(p.period_low)}}</td>
            <td class="neg">${{fmtPct(p.drawdown_from_high_pct)}}</td>
          </tr>
        `;
      }}).join("");

      drawChart(r.bars || []);
    }}

    function initTabs() {{
      const tabsEl = document.getElementById("symbol-tabs");
      tabsEl.innerHTML = REPORTS.map((r, i) => `
        <button class="tab-btn ${{i === 0 ? "active" : ""}}" onclick="renderReport(${{i}})">
          ${{r.symbol}}
        </button>
      `).join("");
      if (REPORTS.length > 0) renderReport(0);
    }}

    initTabs();
  </script>
</body>
</html>
"""
    output_path.write_text(html_content, encoding="utf-8")
    return output_path
