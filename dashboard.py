"""Generate a self-contained, zero-dependency interactive HTML dashboard."""

from __future__ import annotations

from dataclasses import asdict
import html as html_lib
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fed_rates import FedRateHistory
    from nasdaq_drawdown import IndexDrawdownReport


def _serialize_report_for_ui(report: IndexDrawdownReport) -> dict[str, Any]:
    """Convert IndexDrawdownReport into a compact JSON structure for the frontend."""
    raw = asdict(report)
    # Compact bar tuples: [date, open, high, low, close, volume, running_close_ath, drawdown_pct]
    compact_bars = [
        [
            b["date"],
            b["open"],
            b["high"],
            b["low"],
            b["close"],
            b["volume"],
            b["running_close_ath"],
            b["drawdown_pct"],
        ]
        for b in raw.pop("bars", [])
    ]
    raw["bars"] = compact_bars
    return raw


def generate_dashboard_html(
    reports: list[IndexDrawdownReport],
    is_demo: bool = False,
    fed_rates: FedRateHistory | None = None,
) -> str:
    """Render a complete standalone interactive HTML dashboard for one or more reports."""
    if not reports:
        raise ValueError("At least one IndexDrawdownReport is required to build a dashboard.")

    payload = {
        "is_demo": is_demo,
        "reports": [_serialize_report_for_ui(report) for report in reports],
        "fed_rates": asdict(fed_rates) if fed_rates is not None else None,
    }
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    primary = reports[0]
    page_title = html_lib.escape(f"{primary.symbol} 多维走势与回撤看板")

    return _HTML_TEMPLATE.replace("__PAGE_TITLE__", page_title).replace(
        "__DASHBOARD_JSON__", safe_json
    )


def write_dashboard(
    reports: list[IndexDrawdownReport],
    output_path: Path,
    is_demo: bool = False,
    fed_rates: FedRateHistory | None = None,
) -> Path:
    """Write the interactive HTML dashboard to disk and return the resolved path."""
    html = generate_dashboard_html(reports, is_demo=is_demo, fed_rates=fed_rates)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>__PAGE_TITLE__</title>
  <style>
    :root {
      --bg: #0b101b;
      --bg-elevated: #121a2b;
      --bg-card: #162033;
      --border: #25324a;
      --text: #e6edf7;
      --text-muted: #8ea0bc;
      --accent: #3b82f6;
      --accent-soft: rgba(59, 130, 246, 0.16);
      --green: #10b981;
      --green-soft: rgba(16, 185, 129, 0.16);
      --red: #ef4444;
      --red-soft: rgba(239, 68, 68, 0.16);
      --amber: #f59e0b;
      --amber-soft: rgba(245, 158, 11, 0.16);
      --purple: #a855f7;
      --cyan: #06b6d4;
      --grid: rgba(148, 163, 184, 0.12);
      --shadow: 0 12px 30px rgba(0, 0, 0, 0.35);
    }

    body.light {
      --bg: #f3f6fb;
      --bg-elevated: #ffffff;
      --bg-card: #ffffff;
      --border: #dce3ef;
      --text: #0f172a;
      --text-muted: #5b6b84;
      --accent: #2563eb;
      --accent-soft: rgba(37, 99, 235, 0.1);
      --green: #059669;
      --green-soft: rgba(5, 150, 105, 0.12);
      --red: #dc2626;
      --red-soft: rgba(220, 38, 38, 0.1);
      --amber: #d97706;
      --amber-soft: rgba(217, 119, 6, 0.12);
      --purple: #7c3aed;
      --cyan: #0891b2;
      --grid: rgba(15, 23, 42, 0.08);
      --shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      font-variant-numeric: tabular-nums;
    }

    .container {
      max-width: 1400px;
      margin: 0 auto;
      padding: 20px 24px 40px;
    }

    .demo-banner {
      background: var(--amber-soft);
      border: 1px solid var(--amber);
      color: var(--amber);
      padding: 10px 16px;
      border-radius: 10px;
      margin-bottom: 16px;
      font-size: 13px;
      font-weight: 600;
    }

    .topbar {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      margin-bottom: 18px;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
    }

    .brand h1 {
      margin: 0;
      font-size: 22px;
      font-weight: 700;
      letter-spacing: -0.02em;
    }

    .badge {
      display: inline-flex;
      align-items: center;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      border: 1px solid transparent;
    }

    .badge-peak { background: var(--green-soft); color: var(--green); border-color: rgba(16,185,129,0.35); }
    .badge-normal { background: var(--accent-soft); color: var(--accent); border-color: rgba(59,130,246,0.35); }
    .badge-pullback { background: var(--amber-soft); color: var(--amber); border-color: rgba(245,158,11,0.35); }
    .badge-correction, .badge-bear { background: var(--red-soft); color: var(--red); border-color: rgba(239,68,68,0.35); }

    .controls-row {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }

    .symbol-tabs {
      display: inline-flex;
      background: var(--bg-elevated);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 3px;
      gap: 3px;
      flex-wrap: wrap;
    }

    .tab-btn, .ctrl-btn {
      border: 1px solid transparent;
      background: transparent;
      color: var(--text-muted);
      padding: 6px 12px;
      border-radius: 7px;
      cursor: pointer;
      font-size: 13px;
      font-weight: 600;
      transition: all 0.15s ease;
    }

    .tab-btn:hover, .ctrl-btn:hover {
      color: var(--text);
      background: var(--accent-soft);
    }

    .tab-btn.active, .ctrl-btn.active {
      background: var(--accent);
      color: #ffffff;
    }

    .theme-btn {
      background: var(--bg-elevated);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 7px 12px;
      border-radius: 9px;
      cursor: pointer;
      font-size: 12px;
      font-weight: 600;
    }

    .hero-card {
      background: linear-gradient(135deg, var(--bg-card), var(--bg-elevated));
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 20px 24px;
      box-shadow: var(--shadow);
      margin-bottom: 18px;
      display: grid;
      grid-template-columns: 1.4fr 1fr;
      gap: 20px;
      align-items: center;
    }

    .hero-price-row {
      display: flex;
      align-items: baseline;
      gap: 14px;
      flex-wrap: wrap;
    }

    .hero-price {
      font-size: 38px;
      font-weight: 800;
      letter-spacing: -0.03em;
    }

    .hero-change {
      font-size: 16px;
      font-weight: 700;
      padding: 4px 10px;
      border-radius: 8px;
    }

    .up { color: var(--green); }
    .down { color: var(--red); }
    .up-bg { color: var(--green); background: var(--green-soft); }
    .down-bg { color: var(--red); background: var(--red-soft); }

    .meta-sub {
      color: var(--text-muted);
      font-size: 13px;
      margin-top: 6px;
    }

    .range-widget {
      background: var(--bg-elevated);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
    }

    .range-header {
      display: flex;
      justify-content: space-between;
      font-size: 12px;
      color: var(--text-muted);
      margin-bottom: 8px;
    }

    .range-bar {
      position: relative;
      height: 10px;
      border-radius: 999px;
      background: linear-gradient(90deg, rgba(239,68,68,0.45), rgba(245,158,11,0.5), rgba(16,185,129,0.55));
      margin: 8px 0;
    }

    .range-dot {
      position: absolute;
      top: 50%;
      width: 14px;
      height: 14px;
      border-radius: 50%;
      background: #ffffff;
      border: 3px solid var(--accent);
      transform: translate(-50%, -50%);
      box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.25);
    }

    .range-labels {
      display: flex;
      justify-content: space-between;
      font-size: 12px;
      font-weight: 600;
    }

    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }

    .card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px 18px;
      box-shadow: var(--shadow);
    }

    .kpi-title {
      font-size: 12px;
      color: var(--text-muted);
      font-weight: 600;
      margin-bottom: 8px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .kpi-main {
      font-size: 26px;
      font-weight: 800;
      letter-spacing: -0.02em;
      margin-bottom: 6px;
    }

    .kpi-sub {
      font-size: 12px;
      color: var(--text-muted);
      display: flex;
      flex-direction: column;
      gap: 3px;
    }

    .ma-pills {
      display: flex;
      flex-direction: column;
      gap: 7px;
      margin-top: 4px;
    }

    .ma-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 13px;
    }

    .pill {
      padding: 2px 8px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 700;
    }

    .chart-card {
      margin-bottom: 18px;
    }

    .chart-toolbar {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 12px;
    }

    .chart-title-group h2 {
      margin: 0;
      font-size: 16px;
      font-weight: 700;
    }

    .chart-title-group p {
      margin: 2px 0 0;
      font-size: 12px;
      color: var(--text-muted);
    }

    .toolbar-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }

    .btn-group {
      display: inline-flex;
      background: var(--bg-elevated);
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 3px;
      gap: 2px;
      flex-wrap: wrap;
    }

    .toggle-chip {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 5px 10px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--bg-elevated);
      color: var(--text-muted);
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      user-select: none;
    }

    .toggle-chip.active {
      color: var(--text);
      border-color: var(--accent);
      background: var(--accent-soft);
    }

    .dot-swatch {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      display: inline-block;
    }

    .canvas-wrap {
      position: relative;
      width: 100%;
    }

    canvas {
      display: block;
      width: 100%;
      cursor: crosshair;
    }

    #priceCanvas { height: 350px; }
    #rangeCanvas { height: 68px; margin-top: 8px; }
    #drawdownCanvas { height: 210px; }

    .date-range-picker {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: var(--bg-elevated);
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 3px 8px;
      flex-wrap: wrap;
    }

    .date-range-picker input[type="date"] {
      background: transparent;
      border: none;
      color: var(--text);
      font-size: 12px;
      font-family: inherit;
      font-weight: 600;
      padding: 3px 2px;
      outline: none;
      color-scheme: dark;
    }

    body.light .date-range-picker input[type="date"] {
      color-scheme: light;
    }

    .range-hint {
      font-size: 11px;
      color: var(--text-muted);
      margin-top: 6px;
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
    }

    .range-stats-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
      gap: 10px;
      margin-top: 12px;
      padding-top: 12px;
      border-top: 1px solid var(--border);
    }

    .range-stat-box {
      background: var(--bg-elevated);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 12px;
    }

    .range-stat-label {
      font-size: 11px;
      color: var(--text-muted);
      font-weight: 600;
      margin-bottom: 4px;
    }

    .range-stat-val {
      font-size: 16px;
      font-weight: 800;
      letter-spacing: -0.01em;
    }

    .range-stat-sub {
      font-size: 11px;
      color: var(--text-muted);
      margin-top: 2px;
    }

    .tooltip {
      position: fixed;
      pointer-events: none;
      z-index: 50;
      background: rgba(15, 23, 42, 0.94);
      color: #f8fafc;
      border: 1px solid rgba(148, 163, 184, 0.3);
      border-radius: 10px;
      padding: 10px 12px;
      font-size: 12px;
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.45);
      min-width: 205px;
      display: none;
    }

    .tooltip-date {
      font-weight: 700;
      font-size: 13px;
      margin-bottom: 6px;
      padding-bottom: 4px;
      border-bottom: 1px solid rgba(148, 163, 184, 0.2);
    }

    .tooltip-row {
      display: flex;
      justify-content: space-between;
      gap: 14px;
      margin: 2px 0;
    }

    .bottom-grid {
      display: grid;
      grid-template-columns: 1.15fr 1fr;
      gap: 16px;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }

    th, td {
      padding: 9px 8px;
      border-bottom: 1px solid var(--border);
      text-align: right;
    }

    th:first-child, td:first-child {
      text-align: left;
    }

    th {
      color: var(--text-muted);
      font-weight: 600;
      font-size: 12px;
    }

    .mini-bar-wrap {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      justify-content: flex-end;
      min-width: 96px;
    }

    .mini-bar {
      height: 6px;
      border-radius: 999px;
      display: inline-block;
    }

    .footer-note {
      margin-top: 18px;
      text-align: center;
      font-size: 12px;
      color: var(--text-muted);
    }

    @media (max-width: 960px) {
      .hero-card, .bottom-grid {
        grid-template-columns: 1fr;
      }
      #priceCanvas { height: 290px; }
      #rangeCanvas { height: 60px; }
      #drawdownCanvas { height: 180px; }
    }
  </style>
</head>
<body>
  <div class="container">
    <div id="demoBanner" class="demo-banner" style="display:none;">
      当前看板使用内置模拟示例数据（--demo 模式）生成，仅用于界面预览，不代表真实实时行情。
    </div>

    <div class="topbar">
      <div class="brand">
        <h1 id="pageHeading">多维走势分析看板</h1>
        <span id="regimeBadge" class="badge"></span>
      </div>
      <div class="controls-row">
        <div id="symbolTabs" class="symbol-tabs"></div>
        <button id="themeToggle" class="theme-btn" type="button">切换浅色/深色</button>
      </div>
    </div>

    <section class="hero-card">
      <div>
        <div class="hero-price-row">
          <span id="heroPrice" class="hero-price">--</span>
          <span id="heroDailyChange" class="hero-change">--</span>
        </div>
        <div id="heroMeta" class="meta-sub">--</div>
      </div>
      <div class="range-widget">
        <div class="range-header">
          <span>52周波动区间位置</span>
          <strong id="week52PosLabel">--</strong>
        </div>
        <div class="range-bar">
          <div id="week52Dot" class="range-dot" style="left: 50%;"></div>
        </div>
        <div class="range-labels">
          <span id="week52LowLabel">--</span>
          <span id="week52HighLabel">--</span>
        </div>
      </div>
    </section>

    <section id="kpiGrid" class="kpi-grid"></section>

    <section class="card chart-card">
      <div class="chart-toolbar">
        <div class="chart-title-group">
          <h2>价格走势与关键均线 / 高点 / 美联储利率参考</h2>
          <p id="chartRangeSummary">拖动鼠标查看任意交易日点位、均线偏离、利率变动与历史回撤</p>
        </div>
        <div class="toolbar-actions">
          <div id="timeframeBtns" class="btn-group"></div>
          <div class="date-range-picker">
            <input id="startDateInput" type="date" aria-label="开始日期" title="选择开始日期" />
            <span style="color:var(--text-muted);font-size:12px;">~</span>
            <input id="endDateInput" type="date" aria-label="结束日期" title="选择结束日期" />
            <button id="applyDateRangeBtn" class="ctrl-btn" type="button">应用</button>
            <button id="resetDateRangeBtn" class="ctrl-btn" type="button">全部</button>
          </div>
          <div id="overlayToggles" style="display:flex; gap:6px; flex-wrap:wrap;"></div>
        </div>
      </div>
      <div class="canvas-wrap">
        <canvas id="priceCanvas"></canvas>
      </div>
      <div class="canvas-wrap">
        <canvas id="rangeCanvas"></canvas>
      </div>
      <div class="range-hint">
        <span>操作提示：拖动下方缩略图蓝框或左右手柄调整日期范围，或在走势图上左键拖拽平移、滚轮缩放（双击缩略图恢复全历史；当前标的和区间已自动保存）</span>
        <span id="rangeSpanInfo">--</span>
      </div>
      <div id="rangeStatsGrid" class="range-stats-grid"></div>
    </section>

    <section class="card chart-card">
      <div class="chart-toolbar">
        <div class="chart-title-group">
          <h2>水下回撤深度走势（Underwater Drawdown）</h2>
          <p id="drawdownSubtitle">实时展示所选时间区间内相对区间前高的回撤深度（虚线为 -5% / -10% 调整 / -20% 熊市参考线）</p>
        </div>
        <div class="toolbar-actions">
          <div id="drawdownModeBtns" class="btn-group">
            <button class="ctrl-btn active" type="button" data-dd-mode="range">相对所选区间高点</button>
            <button class="ctrl-btn" type="button" data-dd-mode="ath">相对当时历史总高点</button>
          </div>
        </div>
      </div>
      <div class="canvas-wrap">
        <canvas id="drawdownCanvas"></canvas>
      </div>
    </section>

    <section class="bottom-grid">
      <div class="card">
        <div class="chart-title-group" style="margin-bottom:10px;">
          <h2>多周期涨跌幅与期间回撤</h2>
          <p>对比不同时间维度下的收益、区间极值与距期间高点回撤</p>
        </div>
        <table>
          <thead>
            <tr>
              <th>周期</th>
              <th>涨跌幅</th>
              <th>期间最低</th>
              <th>期间最高</th>
              <th>距该期高点跌幅</th>
            </tr>
          </thead>
          <tbody id="periodTableBody"></tbody>
        </table>
      </div>

      <div class="card">
        <div class="chart-title-group" style="margin-bottom:10px;">
          <h2>近年年度收益与年内最大回撤</h2>
          <p>评估当前回撤幅度在近年历史波动中的所处水平</p>
        </div>
        <table>
          <thead>
            <tr>
              <th>年份</th>
              <th>年度涨跌</th>
              <th>年内最大回撤</th>
              <th>年末收盘</th>
            </tr>
          </thead>
          <tbody id="annualTableBody"></tbody>
        </table>
      </div>
    </section>

    <div class="footer-note">
      数据来源：Yahoo Finance Chart API &amp; FRED ｜ 所有回撤均基于点位精确计算（跌幅 = (当前点位 - 高点) / 高点 × 100%）
    </div>
  </div>

  <div id="chartTooltip" class="tooltip"></div>

  <script id="dashboard-data" type="application/json">__DASHBOARD_JSON__</script>
  <script>
    (function () {
      const payload = JSON.parse(document.getElementById("dashboard-data").textContent);
      const reports = payload.reports || [];
      const fedRates = payload.fed_rates || null;
      if (!reports.length) return;

      if (payload.is_demo) {
        document.getElementById("demoBanner").style.display = "block";
      }

      const TIMEFRAMES = [
        { code: "1M", label: "1M", days: 30 },
        { code: "3M", label: "3M", days: 90 },
        { code: "6M", label: "6M", days: 180 },
        { code: "YTD", label: "YTD", days: null },
        { code: "1Y", label: "1Y", days: 365 },
        { code: "3Y", label: "3Y", days: 365 * 3 },
        { code: "5Y", label: "5Y", days: 365 * 5 },
        { code: "MAX", label: "MAX", days: Infinity },
      ];

      const MIN_WINDOW_BARS = 5;
      const STORAGE_KEY = "dashboard_view_state_v1";

      const hasFedData = Boolean(fedRates && Array.isArray(fedRates.nodes) && fedRates.nodes.length);

      const state = {
        activeIndex: 0,
        timeframe: "1Y",
        startIdx: 0,
        endIdx: 0,
        drawdownMode: "range", // "range" | "ath"
        hoverVisibleIdx: null,
        maCacheIndex: -1,
        maCache: null,
        overlays: {
          rangeBounds: true,
          ma20: true,
          ma50: true,
          ma200: true,
          ath: true,
          w52: false,
          fedRate: hasFedData,
        },
      };

      function loadSavedViewState() {
        const params = new URLSearchParams(window.location.search);
        let saved = null;
        try {
          const raw = window.localStorage.getItem(STORAGE_KEY);
          if (raw) saved = JSON.parse(raw);
        } catch (_) {}

        const symParam = params.get("sym") || (saved && saved.symbol);
        if (symParam) {
          const found = reports.findIndex(
            (r) => r.symbol.toUpperCase() === symParam.toUpperCase()
          );
          if (found >= 0) state.activeIndex = found;
        }

        const ddParam = params.get("dd") || (saved && saved.drawdownMode);
        if (ddParam === "range" || ddParam === "ath") {
          state.drawdownMode = ddParam;
        }

        const bars = (reports[state.activeIndex] && reports[state.activeIndex].bars) || [];
        if (!bars.length) return;

        const startParam = params.get("start") || (saved && saved.startDate);
        const endParam = params.get("end") || (saved && saved.endDate);
        const tfParam = params.get("tf") || (saved && saved.timeframe);

        if (startParam && endParam) {
          let sIdx = bars.findIndex((b) => b[0] >= startParam);
          if (sIdx === -1) sIdx = bars.length - 1;
          let eIdx = -1;
          for (let i = bars.length - 1; i >= 0; i--) {
            if (bars[i][0] <= endParam) {
              eIdx = i;
              break;
            }
          }
          if (eIdx === -1) eIdx = bars.length - 1;
          if (sIdx > eIdx) [sIdx, eIdx] = [eIdx, sIdx];
          state.startIdx = sIdx;
          state.endIdx = eIdx;
          state.timeframe = tfParam || "CUSTOM";
          return;
        }

        const validTf = TIMEFRAMES.some((t) => t.code === tfParam) ? tfParam : "1Y";
        applyTimeframePreset(validTf, false);
      }

      function persistViewState() {
        const bars = (reports[state.activeIndex] && reports[state.activeIndex].bars) || [];
        if (!bars.length) return;
        const sym = reports[state.activeIndex].symbol;
        const startDate = bars[state.startIdx][0];
        const endDate = bars[state.endIdx][0];

        try {
          window.localStorage.setItem(
            STORAGE_KEY,
            JSON.stringify({
              symbol: sym,
              timeframe: state.timeframe,
              startDate,
              endDate,
              drawdownMode: state.drawdownMode,
            })
          );
        } catch (_) {}

        try {
          const url = new URL(window.location.href);
          url.searchParams.set("sym", sym);
          url.searchParams.set("tf", state.timeframe);
          url.searchParams.set("start", startDate);
          url.searchParams.set("end", endDate);
          url.searchParams.set("dd", state.drawdownMode);
          url.searchParams.delete("_t");
          window.history.replaceState(null, "", url.toString());
        } catch (_) {}
      }

      function applyTimeframePreset(tfCode, shouldPersist = true) {
        const bars = (reports[state.activeIndex] && reports[state.activeIndex].bars) || [];
        state.timeframe = tfCode;
        state.startIdx = getSliceStartIndex(bars, tfCode);
        state.endIdx = Math.max(0, bars.length - 1);
        state.hoverVisibleIdx = null;
        if (shouldPersist) persistViewState();
      }

      function setRangeIndices(sIdx, eIdx, tfCode = "CUSTOM") {
        const bars = (reports[state.activeIndex] && reports[state.activeIndex].bars) || [];
        if (!bars.length) return;
        const maxIdx = bars.length - 1;
        let s = Math.max(0, Math.min(maxIdx, Math.round(sIdx)));
        let e = Math.max(0, Math.min(maxIdx, Math.round(eIdx)));
        if (s > e) [s, e] = [e, s];
        if (bars.length > MIN_WINDOW_BARS && e - s + 1 < MIN_WINDOW_BARS) {
          if (s + MIN_WINDOW_BARS - 1 <= maxIdx) {
            e = s + MIN_WINDOW_BARS - 1;
          } else {
            s = Math.max(0, maxIdx - MIN_WINDOW_BARS + 1);
            e = maxIdx;
          }
        }
        state.startIdx = s;
        state.endIdx = e;
        state.timeframe = s === 0 && e === maxIdx ? "MAX" : tfCode;
        state.hoverVisibleIdx = null;
        persistViewState();
        syncDateInputs();
        renderTimeframeButtons();
        drawCharts();
      }

      function syncDateInputs() {
        const bars = (reports[state.activeIndex] && reports[state.activeIndex].bars) || [];
        const startInput = document.getElementById("startDateInput");
        const endInput = document.getElementById("endDateInput");
        if (!bars.length || !startInput || !endInput) return;
        const minDate = bars[0][0];
        const maxDate = bars[bars.length - 1][0];
        startInput.min = minDate;
        startInput.max = maxDate;
        endInput.min = minDate;
        endInput.max = maxDate;
        startInput.value = bars[state.startIdx][0];
        endInput.value = bars[state.endIdx][0];
      }

      function applyManualDates() {
        const bars = (reports[state.activeIndex] && reports[state.activeIndex].bars) || [];
        if (!bars.length) return;
        let startStr = document.getElementById("startDateInput").value || bars[0][0];
        let endStr = document.getElementById("endDateInput").value || bars[bars.length - 1][0];
        if (startStr > endStr) [startStr, endStr] = [endStr, startStr];

        let sIdx = bars.findIndex((b) => b[0] >= startStr);
        if (sIdx === -1) sIdx = bars.length - 1;
        let eIdx = -1;
        for (let i = bars.length - 1; i >= 0; i--) {
          if (bars[i][0] <= endStr) {
            eIdx = i;
            break;
          }
        }
        if (eIdx === -1) eIdx = 0;
        setRangeIndices(sIdx, eIdx, "CUSTOM");
      }

      function getCachedMAs(idx) {
        if (state.maCacheIndex !== idx || !state.maCache) {
          const bars = reports[idx].bars || [];
          state.maCache = {
            ma20: computeMAArray(bars, 20),
            ma50: computeMAArray(bars, 50),
            ma200: computeMAArray(bars, 200),
          };
          state.maCacheIndex = idx;
        }
        return state.maCache;
      }

      const OVERLAY_DEFS = [
        { key: "rangeBounds", label: "区间高低", color: "#3b82f6" },
        { key: "ma20", label: "MA20", color: "#f59e0b" },
        { key: "ma50", label: "MA50", color: "#06b6d4" },
        { key: "ma200", label: "MA200", color: "#a855f7" },
        { key: "ath", label: "历史高点线", color: "#ef4444" },
        { key: "w52", label: "52周高点线", color: "#10b981" },
        ...(hasFedData
          ? [{ key: "fedRate", label: "美联储利率", color: "#f472b6" }]
          : []),
      ];

      const fmtNum = (n, digits = 2) =>
        n == null ? "--" : Number(n).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
      const fmtSignedPct = (n) => (n == null ? "--" : `${n >= 0 ? "+" : ""}${Number(n).toFixed(2)}%`);
      const fmtVol = (v) => {
        if (!v) return "--";
        if (v >= 1e9) return (v / 1e9).toFixed(2) + "B";
        if (v >= 1e6) return (v / 1e6).toFixed(1) + "M";
        return String(v);
      };

      function cssVar(name) {
        return getComputedStyle(document.body).getPropertyValue(name).trim();
      }

      function computeMAArray(bars, windowSize) {
        const res = new Array(bars.length).fill(null);
        let sum = 0;
        for (let i = 0; i < bars.length; i++) {
          sum += bars[i][4];
          if (i >= windowSize) sum -= bars[i - windowSize][4];
          if (i >= windowSize - 1) res[i] = sum / windowSize;
        }
        return res;
      }

      function getSliceStartIndex(bars, tfCode) {
        if (!bars.length || tfCode === "MAX") return 0;
        const lastDateStr = bars[bars.length - 1][0];
        if (tfCode === "YTD") {
          const yearPrefix = lastDateStr.slice(0, 4) + "-01-01";
          const idx = bars.findIndex((b) => b[0] >= yearPrefix);
          return idx === -1 ? 0 : idx;
        }
        const tf = TIMEFRAMES.find((t) => t.code === tfCode);
        if (!tf || !Number.isFinite(tf.days)) return 0;
        const cutoffMs = Date.parse(lastDateStr + "T00:00:00Z") - tf.days * 86400 * 1000;
        const cutoffStr = new Date(cutoffMs).toISOString().slice(0, 10);
        const idx = bars.findIndex((b) => b[0] >= cutoffStr);
        return idx === -1 ? 0 : idx;
      }

      function renderTimeframeButtons() {
        const tfWrap = document.getElementById("timeframeBtns");
        tfWrap.innerHTML = "";
        TIMEFRAMES.forEach((tf) => {
          const btn = document.createElement("button");
          btn.className = "ctrl-btn" + (tf.code === state.timeframe ? " active" : "");
          btn.type = "button";
          btn.textContent = tf.label;
          btn.onclick = () => {
            applyTimeframePreset(tf.code);
            syncDateInputs();
            renderTimeframeButtons();
            drawCharts();
          };
          tfWrap.appendChild(btn);
        });
      }

      function renderControls() {
        const symWrap = document.getElementById("symbolTabs");
        symWrap.innerHTML = "";
        reports.forEach((r, idx) => {
          const btn = document.createElement("button");
          btn.className = "tab-btn" + (idx === state.activeIndex ? " active" : "");
          btn.type = "button";
          btn.textContent = `${r.symbol}`;
          btn.onclick = () => {
            state.activeIndex = idx;
            applyTimeframePreset(state.timeframe === "CUSTOM" ? "1Y" : state.timeframe);
            renderAll();
          };
          symWrap.appendChild(btn);
        });

        renderTimeframeButtons();

        const ovWrap = document.getElementById("overlayToggles");
        ovWrap.innerHTML = "";
        OVERLAY_DEFS.forEach((def) => {
          const chip = document.createElement("button");
          chip.type = "button";
          chip.className = "toggle-chip" + (state.overlays[def.key] ? " active" : "");
          chip.innerHTML = `<span class="dot-swatch" style="background:${def.color};"></span>${def.label}`;
          chip.onclick = () => {
            state.overlays[def.key] = !state.overlays[def.key];
            renderControls();
            drawCharts();
          };
          ovWrap.appendChild(chip);
        });
      }

      function renderSummaryAndTables() {
        const r = reports[state.activeIndex];
        document.title = `${r.symbol} 多维走势与回撤看板`;
        document.getElementById("pageHeading").textContent = `${r.name} (${r.symbol}) 多维走势看板`;

        const badge = document.getElementById("regimeBadge");
        badge.textContent = r.regime_label;
        badge.className = `badge badge-${r.regime_level}`;

        document.getElementById("heroPrice").textContent = fmtNum(r.current_price);
        const dailyEl = document.getElementById("heroDailyChange");
        if (r.daily_change_pct != null) {
          const isUp = r.daily_change_pct >= 0;
          dailyEl.className = `hero-change ${isUp ? "up-bg" : "down-bg"}`;
          dailyEl.textContent = `${isUp ? "+" : ""}${fmtNum(r.daily_change_points)} (${fmtSignedPct(r.daily_change_pct)})`;
        } else {
          dailyEl.className = "hero-change";
          dailyEl.textContent = "前收未知";
        }

        const firstDt = r.bars.length ? r.bars[0][0] : "--";
        const lastDt = r.bars.length ? r.bars[r.bars.length - 1][0] : "--";
        document.getElementById("heroMeta").textContent =
          `数据时间: ${r.market_time_utc} ｜ 数据粒度: ${r.data_granularity || "1d (日线)"} ｜ 历史跨度: ${firstDt} ~ ${lastDt} (${r.bars.length.toLocaleString()} 个交易日) ｜ 前收: ${fmtNum(r.previous_close)}`;

        document.getElementById("week52PosLabel").textContent = `位于 52 周区间的 ${r.week_52_position_pct.toFixed(1)}% 分位`;
        document.getElementById("week52Dot").style.left = `${r.week_52_position_pct}%`;
        document.getElementById("week52LowLabel").textContent =
          `低点 ${fmtNum(r.week_52_low)} (+${r.rebound_from_52w_low_pct.toFixed(2)}%)`;
        document.getElementById("week52HighLabel").textContent =
          `高点 ${fmtNum(r.week_52_high.peak_price)} (${fmtSignedPct(r.week_52_high.drawdown_pct)})`;

        const kpiCards = [
          {
            title: "距历史最高点 (盘中)",
            main: fmtSignedPct(r.intraday_ath.drawdown_pct),
            mainCls: r.intraday_ath.drawdown_pct < 0 ? "down" : "up",
            sub: [
              `盘中最高: ${fmtNum(r.intraday_ath.peak_price)} (${r.intraday_ath.peak_date || "--"})`,
              `价差: ${r.intraday_ath.points_diff >= 0 ? "+" : ""}${fmtNum(r.intraday_ath.points_diff)}`,
              `回本需涨: +${r.intraday_ath.recovery_needed_pct.toFixed(2)}%`,
            ],
          },
          {
            title: "距历史最高点 (收盘)",
            main: fmtSignedPct(r.closing_ath.drawdown_pct),
            mainCls: r.closing_ath.drawdown_pct < 0 ? "down" : "up",
            sub: [
              `收盘最高: ${fmtNum(r.closing_ath.peak_price)} (${r.closing_ath.peak_date || "--"})`,
              `价差: ${r.closing_ath.points_diff >= 0 ? "+" : ""}${fmtNum(r.closing_ath.points_diff)}`,
              `回本需涨: +${r.closing_ath.recovery_needed_pct.toFixed(2)}%`,
            ],
          },
          {
            title: "距 52 周最高点",
            main: fmtSignedPct(r.week_52_high.drawdown_pct),
            mainCls: r.week_52_high.drawdown_pct < 0 ? "down" : "up",
            sub: [
              `52周高点: ${fmtNum(r.week_52_high.peak_price)} (${r.week_52_high.peak_date || "--"})`,
              `价差: ${r.week_52_high.points_diff >= 0 ? "+" : ""}${fmtNum(r.week_52_high.points_diff)}`,
              `回本需涨: +${r.week_52_high.recovery_needed_pct.toFixed(2)}%`,
            ],
          },
        ];

        const maRowsHtml = (r.moving_averages || [])
          .map((m) => {
            const cls = m.deviation_pct >= 0 ? "up-bg" : "down-bg";
            return `<div class="ma-row">
              <span>MA${m.window}: <strong>${fmtNum(m.value)}</strong></span>
              <span class="pill ${cls}">${fmtSignedPct(m.deviation_pct)}</span>
            </div>`;
          })
          .join("");

        const volText = r.annualized_volatility_1y_pct != null ? `${r.annualized_volatility_1y_pct.toFixed(2)}%` : "--";

        let html = kpiCards
          .map(
            (c) => `<div class="card">
              <div class="kpi-title"><span>${c.title}</span></div>
              <div class="kpi-main ${c.mainCls}">${c.main}</div>
              <div class="kpi-sub">${c.sub.map((line) => `<span>${line}</span>`).join("")}</div>
            </div>`
          )
          .join("");

        html += `<div class="card">
          <div class="kpi-title"><span>均线偏离 & 波动率</span><span>1Y波动率: <strong>${volText}</strong></span></div>
          <div class="ma-pills">${maRowsHtml || '<span class="meta-sub">历史样本不足以计算均线</span>'}</div>
        </div>`;

        if (r.custom_peak) {
          const cp = r.custom_peak;
          html += `<div class="card">
            <div class="kpi-title"><span>${cp.label}</span></div>
            <div class="kpi-main ${cp.drawdown_pct < 0 ? "down" : "up"}">${fmtSignedPct(cp.drawdown_pct)}</div>
            <div class="kpi-sub">
              <span>参考高点: ${fmtNum(cp.peak_price)}</span>
              <span>价差: ${cp.points_diff >= 0 ? "+" : ""}${fmtNum(cp.points_diff)}</span>
              <span>回本需涨: +${cp.recovery_needed_pct.toFixed(2)}%</span>
            </div>
          </div>`;
        }

        document.getElementById("kpiGrid").innerHTML = html;

        const periodBody = document.getElementById("periodTableBody");
        periodBody.innerHTML = (r.period_metrics || [])
          .map((p) => {
            const cls = p.return_pct >= 0 ? "up" : "down";
            const barColor = p.return_pct >= 0 ? "var(--green)" : "var(--red)";
            const barWidth = Math.min(48, Math.max(4, Math.abs(p.return_pct) * 0.8));
            return `<tr>
              <td><strong>${p.label}</strong> <span style="color:var(--text-muted);font-size:11px;">(${p.code})</span></td>
              <td class="${cls}">
                <span class="mini-bar-wrap">
                  <span class="mini-bar" style="width:${barWidth}px;background:${barColor};"></span>
                  <strong>${fmtSignedPct(p.return_pct)}</strong>
                </span>
              </td>
              <td>${fmtNum(p.period_low)}</td>
              <td>${fmtNum(p.period_high)}</td>
              <td class="${p.drawdown_from_high_pct < 0 ? "down" : "up"}"><strong>${fmtSignedPct(p.drawdown_from_high_pct)}</strong></td>
            </tr>`;
          })
          .join("");

        const annualBody = document.getElementById("annualTableBody");
        annualBody.innerHTML = [...(r.annual_metrics || [])]
          .reverse()
          .map((a) => {
            const cls = a.return_pct >= 0 ? "up" : "down";
            return `<tr>
              <td><strong>${a.year}</strong></td>
              <td class="${cls}"><strong>${fmtSignedPct(a.return_pct)}</strong></td>
              <td class="down"><strong>${fmtSignedPct(a.max_drawdown_pct)}</strong></td>
              <td>${fmtNum(a.year_end_close)}</td>
            </tr>`;
          })
          .join("");
      }

      function setupCanvas(canvas) {
        const dpr = window.devicePixelRatio || 1;
        const rect = canvas.getBoundingClientRect();
        canvas.width = Math.max(1, Math.floor(rect.width * dpr));
        canvas.height = Math.max(1, Math.floor(rect.height * dpr));
        const ctx = canvas.getContext("2d");
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        return { ctx, width: rect.width, height: rect.height };
      }

      function computeRangeMetrics(visible) {
        const firstBar = visible[0];
        const lastBar = visible[visible.length - 1];
        const startClose = firstBar[4];
        const endClose = lastBar[4];
        const periodPts = endClose - startClose;
        const periodRet = startClose > 0 ? (periodPts / startClose) * 100 : 0;

        let rangeHigh = -Infinity;
        let rangeHighDate = firstBar[0];
        let rangeHighIdx = 0;
        let rangeLow = Infinity;
        let rangeLowDate = firstBar[0];
        let rangeLowIdx = 0;

        let peakClose = 0;
        let peakCloseDate = firstBar[0];
        let maxRangeDd = 0;
        let maxDdPeakDate = firstBar[0];
        let maxDdTroughDate = firstBar[0];
        const rangeDrawdowns = new Array(visible.length);
        const dailyReturns = [];

        visible.forEach((b, i) => {
          if (b[2] > rangeHigh) {
            rangeHigh = b[2];
            rangeHighDate = b[0];
            rangeHighIdx = i;
          }
          if (b[3] < rangeLow) {
            rangeLow = b[3];
            rangeLowDate = b[0];
            rangeLowIdx = i;
          }
          if (b[4] > peakClose) {
            peakClose = b[4];
            peakCloseDate = b[0];
          }
          const dd = peakClose > 0 ? ((b[4] / peakClose) - 1) * 100 : 0;
          rangeDrawdowns[i] = dd;
          if (dd < maxRangeDd) {
            maxRangeDd = dd;
            maxDdPeakDate = peakCloseDate;
            maxDdTroughDate = b[0];
          }
          if (i > 0 && visible[i - 1][4] > 0) {
            dailyReturns.push((b[4] / visible[i - 1][4]) - 1);
          }
        });

        let annVol = null;
        if (dailyReturns.length >= 10) {
          const mean = dailyReturns.reduce((a, b) => a + b, 0) / dailyReturns.length;
          const variance =
            dailyReturns.reduce((acc, r) => acc + (r - mean) ** 2, 0) / (dailyReturns.length - 1);
          annVol = Math.sqrt(variance) * Math.sqrt(252) * 100;
        }

        const ddFromRangeHigh = rangeHigh > 0 ? ((endClose / rangeHigh) - 1) * 100 : 0;
        const reboundFromRangeLow = rangeLow > 0 ? ((endClose / rangeLow) - 1) * 100 : 0;

        return {
          firstDate: firstBar[0],
          lastDate: lastBar[0],
          count: visible.length,
          startClose,
          endClose,
          periodPts,
          periodRet,
          rangeHigh,
          rangeHighDate,
          rangeHighIdx,
          rangeLow,
          rangeLowDate,
          rangeLowIdx,
          ddFromRangeHigh,
          reboundFromRangeLow,
          maxRangeDd,
          maxDdPeakDate,
          maxDdTroughDate,
          annVol,
          rangeDrawdowns,
        };
      }

      function buildFedSeriesForVisible(visible) {
        if (!hasFedData || !visible.length) {
          return null;
        }
        const nodes = fedRates.nodes;
        const firstDate = visible[0][0];
        const lastDate = visible[visible.length - 1][0];
        const activeNodes = new Array(visible.length).fill(null);

        let ptr = -1;
        for (let i = 0; i < visible.length; i++) {
          const d = visible[i][0];
          while (ptr + 1 < nodes.length && nodes[ptr + 1].date <= d) {
            ptr++;
          }
          if (ptr >= 0) {
            activeNodes[i] = nodes[ptr];
          }
        }

        const changeMarkers = [];
        const markerByIdx = new Map();
        let barCursor = 0;
        let hikes = 0;
        let cuts = 0;
        let netBp = 0;

        for (let nIdx = 0; nIdx < nodes.length; nIdx++) {
          const node = nodes[nIdx];
          if (node.change_bp === 0) continue;
          if (node.date < firstDate || node.date > lastDate) continue;
          while (barCursor < visible.length && visible[barCursor][0] < node.date) {
            barCursor++;
          }
          if (barCursor >= visible.length) break;
          const entry = { idx: barCursor, node };
          changeMarkers.push(entry);
          markerByIdx.set(barCursor, node);
          if (node.change_bp > 0) hikes++;
          else if (node.change_bp < 0) cuts++;
          netBp += node.change_bp;
        }

        let startNode = null;
        let endNode = null;
        let maxUpper = 0;
        for (let i = 0; i < activeNodes.length; i++) {
          if (activeNodes[i]) {
            if (!startNode) startNode = activeNodes[i];
            endNode = activeNodes[i];
            if (activeNodes[i].rate_upper > maxUpper) maxUpper = activeNodes[i].rate_upper;
          }
        }

        return {
          activeNodes,
          changeMarkers,
          markerByIdx,
          startNode,
          endNode,
          hikes,
          cuts,
          netBp,
          maxUpper,
        };
      }

      function renderRangeStats(rm, fedInfo) {
        const grid = document.getElementById("rangeStatsGrid");
        if (!grid) return;
        const retCls = rm.periodRet >= 0 ? "up" : "down";
        const boxes = [
          {
            label: "所选区间涨跌",
            val: fmtSignedPct(rm.periodRet),
            valCls: retCls,
            sub: `价差: ${rm.periodPts >= 0 ? "+" : ""}${fmtNum(rm.periodPts)} (${fmtNum(rm.startClose, 0)} → ${fmtNum(rm.endClose, 0)})`,
          },
          {
            label: "区间最高点 (盘中)",
            val: fmtNum(rm.rangeHigh),
            valCls: "",
            sub: `日期: ${rm.rangeHighDate} ｜ 末日距高点: ${fmtSignedPct(rm.ddFromRangeHigh)}`,
          },
          {
            label: "区间最低点 (盘中)",
            val: fmtNum(rm.rangeLow),
            valCls: "",
            sub: `日期: ${rm.rangeLowDate} ｜ 末日距低点: +${rm.reboundFromRangeLow.toFixed(2)}%`,
          },
          {
            label: "区间内最大回撤",
            val: `${rm.maxRangeDd.toFixed(2)}%`,
            valCls: rm.maxRangeDd < 0 ? "down" : "up",
            sub: `高→低: ${rm.maxDdPeakDate} → ${rm.maxDdTroughDate}`,
          },
          {
            label: "区间年化波动率",
            val: rm.annVol != null ? `${rm.annVol.toFixed(2)}%` : "--",
            valCls: "",
            sub: `样本: ${rm.count.toLocaleString()} 个交易日`,
          },
        ];
        if (fedInfo && fedInfo.endNode) {
          const netCls = fedInfo.netBp > 0 ? "down" : fedInfo.netBp < 0 ? "up" : "";
          const netText =
            fedInfo.netBp === 0
              ? "维持不变 (0bp)"
              : `${fedInfo.netBp > 0 ? "+" : ""}${fedInfo.netBp}bp`;
          const startLbl = fedInfo.startNode ? fedInfo.startNode.rate_label : "--";
          const endLbl = fedInfo.endNode.rate_label;
          boxes.push({
            label: "区间美联储利率变动",
            val: `${startLbl} → ${endLbl}`,
            valCls: netCls,
            sub: `加息 ${fedInfo.hikes} 次 / 降息 ${fedInfo.cuts} 次 ｜ 净变动: ${netText}`,
          });
        }
        grid.innerHTML = boxes
          .map(
            (b) => `<div class="range-stat-box">
              <div class="range-stat-label">${b.label}</div>
              <div class="range-stat-val ${b.valCls}">${b.val}</div>
              <div class="range-stat-sub">${b.sub}</div>
            </div>`
          )
          .join("");
      }

      function drawCharts() {
        const r = reports[state.activeIndex];
        const bars = r.bars || [];
        if (!bars.length) return;

        const maxIdx = bars.length - 1;
        const startIdx = Math.max(0, Math.min(maxIdx, state.startIdx));
        const endIdx = Math.max(startIdx, Math.min(maxIdx, state.endIdx));
        state.startIdx = startIdx;
        state.endIdx = endIdx;

        const visible = bars.slice(startIdx, endIdx + 1);
        const cached = getCachedMAs(state.activeIndex);
        const ma20 = cached.ma20.slice(startIdx, endIdx + 1);
        const ma50 = cached.ma50.slice(startIdx, endIdx + 1);
        const ma200 = cached.ma200.slice(startIdx, endIdx + 1);

        const rm = computeRangeMetrics(visible);
        document.getElementById("chartRangeSummary").textContent =
          `区间: ${rm.firstDate} ~ ${rm.lastDate} (${rm.count} 个交易日) ｜ 区间涨跌: ${fmtSignedPct(rm.periodRet)} ｜ 最高 ${fmtNum(rm.rangeHigh, 0)} / 最低 ${fmtNum(rm.rangeLow, 0)} ｜ 末日距区间高点: ${fmtSignedPct(rm.ddFromRangeHigh)}`;

        const spanInfo = document.getElementById("rangeSpanInfo");
        if (spanInfo) {
          spanInfo.textContent = `当前选中: ${rm.firstDate} ~ ${rm.lastDate}`;
        }

        const fedInfo = buildFedSeriesForVisible(visible);
        renderRangeStats(rm, fedInfo);
        drawPriceChart(r, visible, { ma20, ma50, ma200 }, rm, fedInfo);
        drawRangeNavigator(bars, startIdx, endIdx);
        drawDrawdownChart(visible, rm);
      }

      function drawPriceChart(r, visible, mas, rm, fedInfo) {
        const canvas = document.getElementById("priceCanvas");
        const { ctx, width, height } = setupCanvas(canvas);
        const pad = { top: 22, right: 74, bottom: 28, left: 14 };
        const plotW = Math.max(10, width - pad.left - pad.right);
        const plotH = Math.max(10, height - pad.top - pad.bottom);

        let minVal = Infinity;
        let maxVal = -Infinity;
        visible.forEach((b, i) => {
          minVal = Math.min(minVal, b[3]);
          maxVal = Math.max(maxVal, b[2]);
          if (state.overlays.ma20 && mas.ma20[i] != null) {
            minVal = Math.min(minVal, mas.ma20[i]);
            maxVal = Math.max(maxVal, mas.ma20[i]);
          }
          if (state.overlays.ma50 && mas.ma50[i] != null) {
            minVal = Math.min(minVal, mas.ma50[i]);
            maxVal = Math.max(maxVal, mas.ma50[i]);
          }
          if (state.overlays.ma200 && mas.ma200[i] != null) {
            minVal = Math.min(minVal, mas.ma200[i]);
            maxVal = Math.max(maxVal, mas.ma200[i]);
          }
        });

        const dataMax = maxVal;
        const athPrice = r.intraday_ath.peak_price;
        const w52Price = r.week_52_high.peak_price;
        const athInScale = athPrice <= dataMax * 1.25 && athPrice >= minVal * 0.75;
        const w52InScale = w52Price <= dataMax * 1.25 && w52Price >= minVal * 0.75;
        if (state.overlays.ath && athInScale) maxVal = Math.max(maxVal, athPrice);
        if (state.overlays.w52 && w52InScale) maxVal = Math.max(maxVal, w52Price);

        if (minVal === maxVal) {
          minVal *= 0.98;
          maxVal *= 1.02;
        }
        const span = maxVal - minVal;
        minVal -= span * 0.07;
        maxVal += span * 0.07;
        const tickDigits = span < 50 ? 2 : 0;

        const xAt = (i) =>
          visible.length === 1
            ? pad.left + plotW / 2
            : pad.left + (i / (visible.length - 1)) * plotW;
        const yAt = (v) => pad.top + ((maxVal - v) / (maxVal - minVal)) * plotH;

        ctx.clearRect(0, 0, width, height);
        const gridColor = cssVar("--grid");
        const muted = cssVar("--text-muted");
        const accent = cssVar("--accent");

        ctx.font = "11px -apple-system, BlinkMacSystemFont, sans-serif";
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        for (let step = 0; step <= 4; step++) {
          const val = minVal + ((maxVal - minVal) * step) / 4;
          const y = yAt(val);
          ctx.strokeStyle = gridColor;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(pad.left, y);
          ctx.lineTo(pad.left + plotW, y);
          ctx.stroke();
          ctx.fillStyle = muted;
          ctx.fillText(fmtNum(val, tickDigits), pad.left + plotW + 6, y);
        }

        ctx.textAlign = "center";
        ctx.textBaseline = "top";
        const tickCount = Math.min(6, visible.length);
        for (let t = 0; t < tickCount; t++) {
          const i = tickCount === 1 ? 0 : Math.round((t * (visible.length - 1)) / (tickCount - 1));
          ctx.fillStyle = muted;
          ctx.fillText(visible[i][0], xAt(i), pad.top + plotH + 8);
        }

        const drawRefLine = (price, label, color, alignRight = false) => {
          const y = yAt(price);
          if (y < pad.top || y > pad.top + plotH) return;
          ctx.save();
          ctx.strokeStyle = color;
          ctx.setLineDash([5, 4]);
          ctx.lineWidth = 1.2;
          ctx.beginPath();
          ctx.moveTo(pad.left, y);
          ctx.lineTo(pad.left + plotW, y);
          ctx.stroke();
          ctx.fillStyle = color;
          ctx.textAlign = alignRight ? "right" : "left";
          ctx.textBaseline = "bottom";
          const tx = alignRight ? pad.left + plotW - 6 : pad.left + 6;
          ctx.fillText(label, tx, y - 3);
          ctx.restore();
        };

        if (state.overlays.rangeBounds) {
          drawRefLine(rm.rangeHigh, `区间最高 ${fmtNum(rm.rangeHigh, tickDigits)} (${rm.rangeHighDate})`, "#3b82f6", false);
          drawRefLine(rm.rangeLow, `区间最低 ${fmtNum(rm.rangeLow, tickDigits)} (${rm.rangeLowDate})`, "#10b981", true);
        }
        if (state.overlays.ath) {
          if (athInScale) {
            drawRefLine(athPrice, `全历史ATH ${fmtNum(athPrice, 0)}`, "#ef4444", true);
          } else {
            ctx.save();
            ctx.fillStyle = "rgba(239, 68, 68, 0.85)";
            ctx.textAlign = "left";
            ctx.textBaseline = "top";
            ctx.fillText(`全历史ATH ${fmtNum(athPrice, 0)} (高于当前区间纵轴)`, pad.left + 6, 4);
            ctx.restore();
          }
        }
        if (state.overlays.w52 && w52InScale) {
          drawRefLine(w52Price, `52W高 ${fmtNum(w52Price, 0)}`, "#10b981", false);
        }

        const grad = ctx.createLinearGradient(0, pad.top, 0, pad.top + plotH);
        grad.addColorStop(0, "rgba(59, 130, 246, 0.30)");
        grad.addColorStop(1, "rgba(59, 130, 246, 0.01)");
        ctx.beginPath();
        visible.forEach((b, i) => {
          const x = xAt(i);
          const y = yAt(b[4]);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.lineTo(xAt(visible.length - 1), pad.top + plotH);
        ctx.lineTo(xAt(0), pad.top + plotH);
        ctx.closePath();
        ctx.fillStyle = grad;
        ctx.fill();

        ctx.beginPath();
        visible.forEach((b, i) => {
          const x = xAt(i);
          const y = yAt(b[4]);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.strokeStyle = accent;
        ctx.lineWidth = 2;
        ctx.stroke();

        const drawMA = (arr, color) => {
          ctx.beginPath();
          let started = false;
          arr.forEach((val, i) => {
            if (val == null) return;
            const x = xAt(i);
            const y = yAt(val);
            if (!started) {
              ctx.moveTo(x, y);
              started = true;
            } else {
              ctx.lineTo(x, y);
            }
          });
          if (started) {
            ctx.strokeStyle = color;
            ctx.lineWidth = 1.4;
            ctx.stroke();
          }
        };
        if (state.overlays.ma20) drawMA(mas.ma20, "#f59e0b");
        if (state.overlays.ma50) drawMA(mas.ma50, "#06b6d4");
        if (state.overlays.ma200) drawMA(mas.ma200, "#a855f7");

        if (state.overlays.fedRate && fedInfo && fedInfo.endNode) {
          const fedMax = Math.max(1.0, fedInfo.maxUpper * 1.18);
          const fedMin = 0.0;
          const fedYAt = (rate) =>
            pad.top + ((fedMax - rate) / (fedMax - fedMin)) * plotH;
          const isLight = document.body.classList.contains("light");
          const pillBg = isLight ? "rgba(255, 255, 255, 0.88)" : "rgba(11, 16, 27, 0.86)";

          ctx.save();
          ctx.beginPath();
          let bandStarted = false;
          const bandLowerPts = [];
          for (let i = 0; i < visible.length; i++) {
            const node = fedInfo.activeNodes[i];
            if (!node) continue;
            const x = xAt(i);
            const yTop = fedYAt(node.rate_upper);
            const yBot = fedYAt(node.rate_lower);
            if (!bandStarted) {
              ctx.moveTo(x, yTop);
              bandStarted = true;
            } else {
              const prevNode = fedInfo.activeNodes[i - 1];
              if (prevNode) ctx.lineTo(x, fedYAt(prevNode.rate_upper));
              ctx.lineTo(x, yTop);
            }
            bandLowerPts.push([x, yBot, i]);
          }
          if (bandStarted && bandLowerPts.length) {
            for (let j = bandLowerPts.length - 1; j >= 0; j--) {
              const [bx, by] = bandLowerPts[j];
              if (j < bandLowerPts.length - 1) {
                const nextNode = fedInfo.activeNodes[bandLowerPts[j + 1][2]];
                if (nextNode) ctx.lineTo(bandLowerPts[j + 1][0], by);
              }
              ctx.lineTo(bx, by);
            }
            ctx.closePath();
            ctx.fillStyle = "rgba(244, 114, 182, 0.14)";
            ctx.fill();
          }
          ctx.restore();

          ctx.save();
          ctx.beginPath();
          let stepStarted = false;
          let prevY = null;
          for (let i = 0; i < visible.length; i++) {
            const node = fedInfo.activeNodes[i];
            if (!node) continue;
            const x = xAt(i);
            const y = fedYAt(node.rate_mid);
            if (!stepStarted) {
              ctx.moveTo(x, y);
              stepStarted = true;
            } else {
              ctx.lineTo(x, prevY);
              ctx.lineTo(x, y);
            }
            prevY = y;
          }
          ctx.strokeStyle = "#f472b6";
          ctx.lineWidth = 1.9;
          ctx.stroke();
          ctx.restore();

          ctx.save();
          ctx.font = "10px -apple-system, BlinkMacSystemFont, sans-serif";
          ctx.textAlign = "left";
          ctx.textBaseline = "middle";
          for (let step = 0; step <= 3; step++) {
            const rVal = (fedMax * step) / 3;
            const ry = fedYAt(rVal);
            const lbl = `${rVal.toFixed(2)}%`;
            const lw = ctx.measureText(lbl).width;
            ctx.fillStyle = pillBg;
            ctx.fillRect(pad.left + 3, ry - 7, lw + 6, 14);
            ctx.fillStyle = "#f472b6";
            ctx.fillText(lbl, pad.left + 6, ry);
          }
          ctx.restore();

          const laneRightX = [-Infinity, -Infinity];
          ctx.save();
          ctx.font = "10px -apple-system, BlinkMacSystemFont, sans-serif";

          fedInfo.changeMarkers.forEach(({ idx, node }, mIdx) => {
            const nx = xAt(idx);
            const ny = fedYAt(node.rate_mid);
            const isHike = node.change_bp > 0;
            const isCut = node.change_bp < 0;
            const nodeColor = isHike ? "#fb7185" : isCut ? "#34d399" : "#f472b6";

            ctx.save();
            ctx.strokeStyle = isHike
              ? "rgba(251, 113, 133, 0.25)"
              : isCut
              ? "rgba(52, 211, 153, 0.25)"
              : "rgba(244, 114, 182, 0.22)";
            ctx.setLineDash([2, 3]);
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(nx, pad.top);
            ctx.lineTo(nx, pad.top + plotH);
            ctx.stroke();
            ctx.restore();

            ctx.beginPath();
            ctx.arc(nx, ny, 4.2, 0, Math.PI * 2);
            ctx.fillStyle = nodeColor;
            ctx.fill();
            ctx.strokeStyle = "#ffffff";
            ctx.lineWidth = 1.4;
            ctx.stroke();

            const sign = node.change_bp > 0 ? "+" : "";
            const shortDate = visible.length > 900 ? node.date.slice(2, 7) : node.date.slice(5);
            const text = `${shortDate} ${node.action}${sign}${node.change_bp}bp → ${node.rate_label}`;
            const textW = ctx.measureText(text).width + 10;
            const lane = mIdx % 2;
            const boxX = Math.max(
              pad.left + 44,
              Math.min(pad.left + plotW - textW - 4, nx - textW / 2)
            );
            if (boxX > laneRightX[lane] + 8) {
              const offsetY = lane === 0 ? -22 : 12;
              let boxY = ny + offsetY;
              if (boxY < pad.top + 2) boxY = ny + 12;
              if (boxY + 16 > pad.top + plotH) boxY = ny - 22;

              ctx.fillStyle = pillBg;
              ctx.strokeStyle = nodeColor;
              ctx.lineWidth = 1;
              ctx.fillRect(boxX, boxY, textW, 16);
              ctx.strokeRect(boxX, boxY, textW, 16);

              ctx.fillStyle = nodeColor;
              ctx.textAlign = "left";
              ctx.textBaseline = "middle";
              ctx.fillText(text, boxX + 5, boxY + 8);
              laneRightX[lane] = boxX + textW;
            }
          });
          ctx.restore();
        }

        if (state.overlays.rangeBounds) {
          const drawDot = (idx, yVal, color) => {
            const dx = xAt(idx);
            const dy = yAt(yVal);
            ctx.beginPath();
            ctx.arc(dx, dy, 4, 0, Math.PI * 2);
            ctx.fillStyle = color;
            ctx.fill();
            ctx.strokeStyle = "#ffffff";
            ctx.lineWidth = 1.5;
            ctx.stroke();
          };
          drawDot(rm.rangeHighIdx, visible[rm.rangeHighIdx][4], "#3b82f6");
          drawDot(rm.rangeLowIdx, visible[rm.rangeLowIdx][4], "#10b981");
        }

        if (state.hoverVisibleIdx != null && visible[state.hoverVisibleIdx]) {
          const hi = state.hoverVisibleIdx;
          const x = xAt(hi);
          const y = yAt(visible[hi][4]);
          ctx.save();
          ctx.strokeStyle = muted;
          ctx.setLineDash([4, 4]);
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(x, pad.top);
          ctx.lineTo(x, pad.top + plotH);
          ctx.stroke();
          ctx.beginPath();
          ctx.moveTo(pad.left, y);
          ctx.lineTo(pad.left + plotW, y);
          ctx.stroke();
          ctx.restore();

          ctx.beginPath();
          ctx.arc(x, y, 4.5, 0, Math.PI * 2);
          ctx.fillStyle = accent;
          ctx.fill();
          ctx.strokeStyle = "#ffffff";
          ctx.lineWidth = 1.5;
          ctx.stroke();
        }
      }

      function drawDrawdownChart(visible, rm) {
        const canvas = document.getElementById("drawdownCanvas");
        const { ctx, width, height } = setupCanvas(canvas);
        const pad = { top: 14, right: 74, bottom: 26, left: 14 };
        const plotW = Math.max(10, width - pad.left - pad.right);
        const plotH = Math.max(10, height - pad.top - pad.bottom);

        const seriesDd =
          state.drawdownMode === "range" ? rm.rangeDrawdowns : visible.map((b) => b[7]);
        const lowestDd = Math.min(0, ...seriesDd);
        const minDd = Math.min(-6, lowestDd * 1.12);
        const maxDd = 0;

        const xAt = (i) =>
          visible.length === 1
            ? pad.left + plotW / 2
            : pad.left + (i / (visible.length - 1)) * plotW;
        const yAt = (v) => pad.top + ((maxDd - v) / (maxDd - minDd)) * plotH;

        ctx.clearRect(0, 0, width, height);
        const gridColor = cssVar("--grid");
        const muted = cssVar("--text-muted");
        const red = cssVar("--red");

        ctx.font = "11px -apple-system, BlinkMacSystemFont, sans-serif";
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        for (let step = 0; step <= 3; step++) {
          const val = (minDd * step) / 3;
          const y = yAt(val);
          ctx.strokeStyle = gridColor;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(pad.left, y);
          ctx.lineTo(pad.left + plotW, y);
          ctx.stroke();
          ctx.fillStyle = muted;
          ctx.fillText(`${val.toFixed(1)}%`, pad.left + plotW + 6, y);
        }

        [
          { v: -5, label: "-5%", color: "rgba(245, 158, 11, 0.55)" },
          { v: -10, label: "-10% 调整", color: "rgba(249, 115, 22, 0.65)" },
          { v: -20, label: "-20% 熊市", color: "rgba(239, 68, 68, 0.75)" },
        ].forEach((th) => {
          if (th.v < minDd) return;
          const y = yAt(th.v);
          ctx.save();
          ctx.strokeStyle = th.color;
          ctx.setLineDash([4, 4]);
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(pad.left, y);
          ctx.lineTo(pad.left + plotW, y);
          ctx.stroke();

          ctx.setLineDash([]);
          const textW = ctx.measureText(th.label).width;
          const labelX = pad.left + 8;
          const labelY = y - 16;
          ctx.fillStyle = document.body.classList.contains("light")
            ? "rgba(255, 255, 255, 0.85)"
            : "rgba(11, 16, 27, 0.82)";
          ctx.fillRect(labelX - 3, labelY, textW + 6, 14);
          ctx.fillStyle = th.color;
          ctx.textAlign = "left";
          ctx.textBaseline = "top";
          ctx.fillText(th.label, labelX, labelY + 1);
          ctx.restore();
        });

        const grad = ctx.createLinearGradient(0, pad.top, 0, pad.top + plotH);
        grad.addColorStop(0, "rgba(239, 68, 68, 0.08)");
        grad.addColorStop(1, "rgba(239, 68, 68, 0.42)");
        ctx.beginPath();
        ctx.moveTo(xAt(0), yAt(0));
        seriesDd.forEach((dd, i) => ctx.lineTo(xAt(i), yAt(dd)));
        ctx.lineTo(xAt(visible.length - 1), yAt(0));
        ctx.closePath();
        ctx.fillStyle = grad;
        ctx.fill();

        ctx.beginPath();
        seriesDd.forEach((dd, i) => {
          const x = xAt(i);
          const y = yAt(dd);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.strokeStyle = red;
        ctx.lineWidth = 1.6;
        ctx.stroke();

        ctx.textAlign = "center";
        ctx.textBaseline = "top";
        const tickCount = Math.min(6, visible.length);
        for (let t = 0; t < tickCount; t++) {
          const i = tickCount === 1 ? 0 : Math.round((t * (visible.length - 1)) / (tickCount - 1));
          ctx.fillStyle = muted;
          ctx.fillText(visible[i][0], xAt(i), pad.top + plotH + 6);
        }

        if (state.hoverVisibleIdx != null && visible[state.hoverVisibleIdx]) {
          const hi = state.hoverVisibleIdx;
          const x = xAt(hi);
          const y = yAt(seriesDd[hi]);
          ctx.save();
          ctx.strokeStyle = muted;
          ctx.setLineDash([4, 4]);
          ctx.beginPath();
          ctx.moveTo(x, pad.top);
          ctx.lineTo(x, pad.top + plotH);
          ctx.stroke();
          ctx.restore();

          ctx.beginPath();
          ctx.arc(x, y, 4, 0, Math.PI * 2);
          ctx.fillStyle = red;
          ctx.fill();
          ctx.strokeStyle = "#ffffff";
          ctx.lineWidth = 1.5;
          ctx.stroke();
        }
      }

      function drawRangeNavigator(bars, startIdx, endIdx) {
        const canvas = document.getElementById("rangeCanvas");
        if (!canvas || !bars.length) return;
        const { ctx, width, height } = setupCanvas(canvas);
        const pad = { top: 8, right: 74, bottom: 18, left: 14 };
        const plotW = Math.max(10, width - pad.left - pad.right);
        const plotH = Math.max(10, height - pad.top - pad.bottom);

        let minC = Infinity;
        let maxC = -Infinity;
        bars.forEach((b) => {
          if (b[4] < minC) minC = b[4];
          if (b[4] > maxC) maxC = b[4];
        });
        if (minC === maxC) {
          minC *= 0.98;
          maxC *= 1.02;
        }
        const maxIdx = Math.max(1, bars.length - 1);
        const xAt = (i) =>
          bars.length === 1 ? pad.left + plotW / 2 : pad.left + (i / maxIdx) * plotW;
        const yAt = (v) => pad.top + ((maxC - v) / (maxC - minC)) * plotH;

        ctx.clearRect(0, 0, width, height);
        const muted = cssVar("--text-muted");
        const accent = cssVar("--accent");
        const border = cssVar("--border");

        ctx.strokeStyle = border;
        ctx.lineWidth = 1;
        ctx.strokeRect(pad.left, pad.top, plotW, plotH);

        const stride = Math.max(1, Math.floor(bars.length / Math.max(300, plotW)));
        ctx.beginPath();
        let firstX = pad.left;
        for (let i = 0; i < bars.length; i += stride) {
          const x = xAt(i);
          const y = yAt(bars[i][4]);
          if (i === 0) {
            firstX = x;
            ctx.moveTo(x, y);
          } else {
            ctx.lineTo(x, y);
          }
        }
        const lastX = xAt(bars.length - 1);
        ctx.lineTo(lastX, yAt(bars[bars.length - 1][4]));
        ctx.strokeStyle = muted;
        ctx.lineWidth = 1.1;
        ctx.stroke();

        ctx.lineTo(lastX, pad.top + plotH);
        ctx.lineTo(firstX, pad.top + plotH);
        ctx.closePath();
        ctx.fillStyle = "rgba(148, 163, 184, 0.14)";
        ctx.fill();

        const selLeft = xAt(startIdx);
        const selRight = Math.max(selLeft + 6, xAt(endIdx));
        const maskColor = document.body.classList.contains("light")
          ? "rgba(15, 23, 42, 0.10)"
          : "rgba(5, 8, 15, 0.55)";

        ctx.fillStyle = maskColor;
        if (selLeft > pad.left) {
          ctx.fillRect(pad.left, pad.top, selLeft - pad.left, plotH);
        }
        if (selRight < pad.left + plotW) {
          ctx.fillRect(selRight, pad.top, pad.left + plotW - selRight, plotH);
        }

        ctx.fillStyle = "rgba(59, 130, 246, 0.16)";
        ctx.fillRect(selLeft, pad.top, selRight - selLeft, plotH);
        ctx.strokeStyle = accent;
        ctx.lineWidth = 1.6;
        ctx.strokeRect(selLeft, pad.top, selRight - selLeft, plotH);

        const drawHandle = (hx) => {
          const hw = 7;
          const hh = 20;
          const hy = pad.top + (plotH - hh) / 2;
          ctx.fillStyle = accent;
          ctx.fillRect(hx - hw / 2, hy, hw, hh);
          ctx.fillStyle = "#ffffff";
          ctx.fillRect(hx - 1, hy + 5, 2, hh - 10);
        };
        drawHandle(selLeft);
        drawHandle(selRight);

        ctx.font = "10px -apple-system, BlinkMacSystemFont, sans-serif";
        ctx.fillStyle = muted;
        ctx.textAlign = "center";
        ctx.textBaseline = "top";
        const ticks = Math.min(7, bars.length);
        for (let t = 0; t < ticks; t++) {
          const i = ticks === 1 ? 0 : Math.round((t * (bars.length - 1)) / (ticks - 1));
          ctx.fillText(bars[i][0].slice(0, 7), xAt(i), pad.top + plotH + 4);
        }
      }

      function attachRangeBrush() {
        const canvas = document.getElementById("rangeCanvas");
        if (!canvas) return;

        let dragMode = null;
        let anchorX = 0;
        let origStart = 0;
        let origEnd = 0;

        const getLayout = () => {
          const rect = canvas.getBoundingClientRect();
          const padLeft = 14;
          const plotW = Math.max(10, rect.width - 14 - 74);
          return { rect, padLeft, plotW };
        };

        const xToIdx = (relX, padLeft, plotW, len) => {
          const ratio = Math.max(0, Math.min(1, (relX - padLeft) / plotW));
          return Math.round(ratio * Math.max(0, len - 1));
        };

        const idxToX = (idx, padLeft, plotW, len) =>
          len <= 1 ? padLeft + plotW / 2 : padLeft + (idx / (len - 1)) * plotW;

        canvas.addEventListener("mousemove", (evt) => {
          const bars = (reports[state.activeIndex] && reports[state.activeIndex].bars) || [];
          if (!bars.length) return;
          const { rect, padLeft, plotW } = getLayout();
          const relX = evt.clientX - rect.left;

          if (!dragMode) {
            const leftX = idxToX(state.startIdx, padLeft, plotW, bars.length);
            const rightX = idxToX(state.endIdx, padLeft, plotW, bars.length);
            if (Math.abs(relX - leftX) <= 8 || Math.abs(relX - rightX) <= 8) {
              canvas.style.cursor = "ew-resize";
            } else if (relX >= leftX && relX <= rightX) {
              canvas.style.cursor = "grab";
            } else {
              canvas.style.cursor = "crosshair";
            }
            return;
          }

          const deltaBars = Math.round(((relX - anchorX) / plotW) * (bars.length - 1));
          if (dragMode === "left") {
            const nextStart = Math.max(0, Math.min(origEnd - MIN_WINDOW_BARS + 1, origStart + deltaBars));
            setRangeIndices(nextStart, origEnd);
          } else if (dragMode === "right") {
            const nextEnd = Math.min(bars.length - 1, Math.max(origStart + MIN_WINDOW_BARS - 1, origEnd + deltaBars));
            setRangeIndices(origStart, nextEnd);
          } else if (dragMode === "move") {
            const span = origEnd - origStart;
            let nextStart = origStart + deltaBars;
            nextStart = Math.max(0, Math.min(bars.length - 1 - span, nextStart));
            setRangeIndices(nextStart, nextStart + span);
          } else if (dragMode === "new") {
            const currIdx = xToIdx(relX, padLeft, plotW, bars.length);
            setRangeIndices(origStart, currIdx);
          }
        });

        canvas.addEventListener("mousedown", (evt) => {
          const bars = (reports[state.activeIndex] && reports[state.activeIndex].bars) || [];
          if (!bars.length) return;
          const { rect, padLeft, plotW } = getLayout();
          const relX = evt.clientX - rect.left;
          const leftX = idxToX(state.startIdx, padLeft, plotW, bars.length);
          const rightX = idxToX(state.endIdx, padLeft, plotW, bars.length);

          anchorX = relX;
          origStart = state.startIdx;
          origEnd = state.endIdx;

          if (Math.abs(relX - leftX) <= 8) {
            dragMode = "left";
          } else if (Math.abs(relX - rightX) <= 8) {
            dragMode = "right";
          } else if (relX > leftX && relX < rightX) {
            dragMode = "move";
            canvas.style.cursor = "grabbing";
          } else {
            dragMode = "new";
            origStart = xToIdx(relX, padLeft, plotW, bars.length);
          }
        });

        window.addEventListener("mouseup", () => {
          if (dragMode) {
            dragMode = null;
            canvas.style.cursor = "grab";
          }
        });

        canvas.addEventListener("dblclick", () => {
          applyTimeframePreset("MAX");
          syncDateInputs();
          renderTimeframeButtons();
          drawCharts();
        });
      }

      function attachChartInteractions(canvasId) {
        const canvas = document.getElementById(canvasId);
        const tooltip = document.getElementById("chartTooltip");
        let panDragging = false;
        let panStartX = 0;
        let panOrigStart = 0;
        let panOrigEnd = 0;

        canvas.addEventListener("mousedown", (evt) => {
          if (evt.button !== 0) return;
          panDragging = true;
          panStartX = evt.clientX;
          panOrigStart = state.startIdx;
          panOrigEnd = state.endIdx;
          tooltip.style.display = "none";
          canvas.style.cursor = "grabbing";
        });

        window.addEventListener("mouseup", () => {
          if (panDragging) {
            panDragging = false;
            canvas.style.cursor = "crosshair";
          }
        });

        canvas.addEventListener("mousemove", (evt) => {
          const r = reports[state.activeIndex];
          const bars = r.bars || [];
          if (!bars.length) return;

          const rect = canvas.getBoundingClientRect();
          const padLeft = 14;
          const plotW = Math.max(10, rect.width - 14 - 74);

          if (panDragging) {
            const span = panOrigEnd - panOrigStart;
            if (span >= bars.length - 1) return;
            const deltaX = evt.clientX - panStartX;
            const deltaBars = Math.round((-deltaX / plotW) * span);
            let nextStart = panOrigStart + deltaBars;
            nextStart = Math.max(0, Math.min(bars.length - 1 - span, nextStart));
            setRangeIndices(nextStart, nextStart + span);
            return;
          }

          const startIdx = state.startIdx;
          const visible = bars.slice(startIdx, state.endIdx + 1);
          if (!visible.length) return;

          const relX = evt.clientX - rect.left;
          const ratio = Math.max(0, Math.min(1, (relX - padLeft) / plotW));
          const idx = Math.round(ratio * (visible.length - 1));
          state.hoverVisibleIdx = idx;
          drawCharts();

          const bar = visible[idx];
          const cached = getCachedMAs(state.activeIndex);
          const ma20 = cached.ma20[startIdx + idx];
          const ma50 = cached.ma50[startIdx + idx];
          const ma200 = cached.ma200[startIdx + idx];

          let rangePeakUpToIdx = 0;
          for (let k = 0; k <= idx; k++) {
            if (visible[k][4] > rangePeakUpToIdx) rangePeakUpToIdx = visible[k][4];
          }
          const rangeDdPct = rangePeakUpToIdx > 0 ? ((bar[4] / rangePeakUpToIdx) - 1) * 100 : 0;

          let fedTooltipRows = "";
          const fedVisible = buildFedSeriesForVisible(visible);
          if (fedVisible) {
            const activeFed = fedVisible.activeNodes[idx];
            const exactEvent = fedVisible.markerByIdx.get(idx);
            if (exactEvent) {
              const sign = exactEvent.change_bp > 0 ? "+" : "";
              const evColor = exactEvent.change_bp > 0 ? "#fb7185" : "#34d399";
              fedTooltipRows = `
                <div class="tooltip-row"><span>美联储利率</span><strong style="color:#f472b6;">${exactEvent.rate_label}</strong></div>
                <div class="tooltip-row"><span>★ 变更节点</span><strong style="color:${evColor};">${exactEvent.date} ${exactEvent.action}${sign}${exactEvent.change_bp}bp</strong></div>
                <div class="tooltip-row"><span>调整明细</span><span>${exactEvent.previous_label || "--"} → ${exactEvent.rate_label}</span></div>
              `;
            } else if (activeFed) {
              const sign = activeFed.change_bp > 0 ? "+" : "";
              const lastMove =
                activeFed.change_bp !== 0
                  ? `${activeFed.date} ${activeFed.action}${sign}${activeFed.change_bp}bp`
                  : `${activeFed.date} 基准`;
              fedTooltipRows = `
                <div class="tooltip-row"><span>美联储利率</span><strong style="color:#f472b6;">${activeFed.rate_label}</strong></div>
                <div class="tooltip-row"><span>最近调整</span><span>${lastMove}</span></div>
              `;
            }
          }

          tooltip.innerHTML = `
            <div class="tooltip-date">${bar[0]}</div>
            <div class="tooltip-row"><span>收盘价</span><strong>${fmtNum(bar[4])}</strong></div>
            <div class="tooltip-row"><span>开 / 高 / 低</span><span>${fmtNum(bar[1], 0)} / ${fmtNum(bar[2], 0)} / ${fmtNum(bar[3], 0)}</span></div>
            <div class="tooltip-row"><span>距所选区间前高</span><strong style="color:#60a5fa;">${fmtSignedPct(rangeDdPct)}</strong></div>
            <div class="tooltip-row"><span>当时收盘ATH</span><span>${fmtNum(bar[6])}</span></div>
            <div class="tooltip-row"><span>距当时ATH回撤</span><strong style="color:#f87171;">${fmtSignedPct(bar[7])}</strong></div>
            <div class="tooltip-row"><span>MA20 / 50 / 200</span><span>${fmtNum(ma20, 0)} / ${fmtNum(ma50, 0)} / ${fmtNum(ma200, 0)}</span></div>
            ${fedTooltipRows}
            <div class="tooltip-row"><span>成交量</span><span>${fmtVol(bar[5])}</span></div>
          `;
          tooltip.style.display = "block";
          const tipW = 250;
          const left = evt.clientX + 16 + tipW > window.innerWidth ? evt.clientX - tipW - 12 : evt.clientX + 16;
          const top = Math.min(window.innerHeight - 255, Math.max(12, evt.clientY - 24));
          tooltip.style.left = left + "px";
          tooltip.style.top = top + "px";
        });

        canvas.addEventListener("mouseleave", () => {
          state.hoverVisibleIdx = null;
          tooltip.style.display = "none";
          drawCharts();
        });

        canvas.addEventListener(
          "wheel",
          (evt) => {
            const bars = (reports[state.activeIndex] && reports[state.activeIndex].bars) || [];
            if (bars.length <= MIN_WINDOW_BARS) return;
            evt.preventDefault();
            tooltip.style.display = "none";

            const rect = canvas.getBoundingClientRect();
            const padLeft = 14;
            const plotW = Math.max(10, rect.width - 14 - 74);
            const anchorRatio = Math.max(0, Math.min(1, (evt.clientX - rect.left - padLeft) / plotW));

            const curSpan = Math.max(MIN_WINDOW_BARS - 1, state.endIdx - state.startIdx);
            const factor = evt.deltaY < 0 ? 0.82 : 1.22;
            const nextSpan = Math.max(
              MIN_WINDOW_BARS - 1,
              Math.min(bars.length - 1, Math.round(curSpan * factor))
            );
            const anchorIdx = state.startIdx + Math.round(anchorRatio * curSpan);
            let nextStart = anchorIdx - Math.round(anchorRatio * nextSpan);
            nextStart = Math.max(0, Math.min(bars.length - 1 - nextSpan, nextStart));
            setRangeIndices(nextStart, nextStart + nextSpan);
          },
          { passive: false }
        );
      }

      function syncDrawdownModeButtons() {
        document.querySelectorAll("#drawdownModeBtns [data-dd-mode]").forEach((b) => {
          b.classList.toggle("active", b.getAttribute("data-dd-mode") === state.drawdownMode);
        });
        document.getElementById("drawdownSubtitle").textContent =
          state.drawdownMode === "range"
            ? "实时展示所选时间区间内相对区间前高的回撤深度（虚线为 -5% / -10% 调整 / -20% 熊市参考线）"
            : "实时展示每个交易日收盘价相对于当时历史最高收盘价的回撤幅度（虚线为 -5% / -10% 调整 / -20% 熊市参考线）";
      }

      document.querySelectorAll("#drawdownModeBtns [data-dd-mode]").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.drawdownMode = btn.getAttribute("data-dd-mode") || "range";
          syncDrawdownModeButtons();
          persistViewState();
          drawCharts();
        });
      });

      document.getElementById("applyDateRangeBtn").addEventListener("click", applyManualDates);
      document.getElementById("startDateInput").addEventListener("change", applyManualDates);
      document.getElementById("endDateInput").addEventListener("change", applyManualDates);
      document.getElementById("resetDateRangeBtn").addEventListener("click", () => {
        applyTimeframePreset("MAX");
        syncDateInputs();
        renderTimeframeButtons();
        drawCharts();
      });

      document.getElementById("themeToggle").addEventListener("click", () => {
        document.body.classList.toggle("light");
        drawCharts();
      });

      window.addEventListener("resize", () => drawCharts());

      function renderAll() {
        syncDrawdownModeButtons();
        syncDateInputs();
        renderControls();
        renderSummaryAndTables();
        drawCharts();
      }

      loadSavedViewState();
      attachRangeBrush();
      attachChartInteractions("priceCanvas");
      attachChartInteractions("drawdownCanvas");
      renderAll();
      persistViewState();
    })();
  </script>
</body>
</html>
"""
