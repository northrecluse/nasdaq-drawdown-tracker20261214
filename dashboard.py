"""Generate a self-contained interactive HTML drawdown and trend dashboard."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from nasdaq_drawdown import IndexDrawdownReport


def _serialize_reports(reports: list[IndexDrawdownReport]) -> list[dict[str, Any]]:
    """Serialize IndexDrawdownReport instances into JSON-ready dictionaries."""
    payload: list[dict[str, Any]] = []
    for rep in reports:
        item = asdict(rep)
        item["bars"] = [
            {
                "date": b.date,
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": b.volume,
                "running_close_ath": b.running_close_ath,
                "drawdown_pct": b.drawdown_pct,
            }
            for b in rep.bars
        ]
        payload.append(item)
    return payload


def build_dashboard_html(
    reports: list[IndexDrawdownReport],
    is_demo: bool = False,
) -> str:
    """Build complete standalone HTML dashboard string for one or more index reports."""
    if not reports:
        raise ValueError("reports must not be empty.")

    data_json = json.dumps(_serialize_reports(reports), ensure_ascii=False).replace(
        "</", "<\\/"
    )
    demo_flag = "true" if is_demo else "false"
    primary = reports[0]
    page_title = f"{primary.name} ({primary.symbol}) 多维走势看板"

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="dark">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{page_title}</title>
<style>
  :root[data-theme="dark"] {{
    --bg-body: #090d16;
    --bg-card: #111827;
    --bg-card-2: #0f172a;
    --bg-pill: #1e293b;
    --bg-input: #0b1220;
    --bg-row-hover: rgba(56, 189, 248, 0.06);
    --border: #1f2937;
    --border-soft: rgba(148, 163, 184, 0.16);
    --text-main: #f8fafc;
    --text-sub: #94a3b8;
    --text-muted: #64748b;
    --accent: #38bdf8;
    --accent-soft: rgba(56, 189, 248, 0.14);
    --pos: #22c55e;
    --pos-soft: rgba(34, 197, 94, 0.14);
    --neg: #f43f5e;
    --neg-soft: rgba(244, 63, 94, 0.14);
    --warn: #f59e0b;
    --warn-soft: rgba(245, 158, 11, 0.16);
    --ma20: #38bdf8;
    --ma50: #a78bfa;
    --ma200: #fb923c;
    --ath-line: #f43f5e;
    --w52-line: #f59e0b;
    --ext-line: #10b981;
    --grid: rgba(148, 163, 184, 0.11);
    --crosshair: rgba(226, 232, 240, 0.45);
    --nav-mask: rgba(9, 13, 22, 0.72);
  }}

  :root[data-theme="light"] {{
    --bg-body: #f1f5f9;
    --bg-card: #ffffff;
    --bg-card-2: #f8fafc;
    --bg-pill: #e2e8f0;
    --bg-input: #f8fafc;
    --bg-row-hover: rgba(2, 132, 199, 0.05);
    --border: #e2e8f0;
    --border-soft: rgba(15, 23, 42, 0.12);
    --text-main: #0f172a;
    --text-sub: #475569;
    --text-muted: #64748b;
    --accent: #0284c7;
    --accent-soft: rgba(2, 132, 199, 0.12);
    --pos: #16a34a;
    --pos-soft: rgba(22, 163, 74, 0.12);
    --neg: #e11d48;
    --neg-soft: rgba(225, 29, 72, 0.12);
    --warn: #d97706;
    --warn-soft: rgba(217, 119, 6, 0.14);
    --ma20: #0284c7;
    --ma50: #7c3aed;
    --ma200: #ea580c;
    --ath-line: #e11d48;
    --w52-line: #d97706;
    --ext-line: #059669;
    --grid: rgba(15, 23, 42, 0.08);
    --crosshair: rgba(15, 23, 42, 0.35);
    --nav-mask: rgba(241, 245, 249, 0.74);
  }}

  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}

  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
    background: var(--bg-body);
    color: var(--text-main);
    line-height: 1.45;
    padding: 16px 20px 48px;
  }}

  .container {{
    max-width: 1460px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}

  .card {{
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px 18px;
  }}

  /* Top Header */
  .topbar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    padding: 12px 18px;
  }}

  .brand-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }}

  .brand-title {{
    font-size: 18px;
    font-weight: 700;
    letter-spacing: -0.01em;
  }}

  .regime-badge {{
    font-size: 12px;
    font-weight: 600;
    padding: 3px 10px;
    border-radius: 999px;
    background: var(--warn-soft);
    color: var(--warn);
    border: 1px solid rgba(245, 158, 11, 0.32);
  }}

  .regime-badge.peak, .regime-badge.normal {{
    background: var(--pos-soft);
    color: var(--pos);
    border-color: rgba(34, 197, 94, 0.32);
  }}

  .regime-badge.correction, .regime-badge.bear {{
    background: var(--neg-soft);
    color: var(--neg);
    border-color: rgba(244, 63, 94, 0.35);
  }}

  .demo-tag {{
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 6px;
    background: var(--accent-soft);
    color: var(--accent);
  }}

  .top-controls {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }}

  .btn {{
    background: var(--bg-pill);
    color: var(--text-main);
    border: 1px solid var(--border-soft);
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s ease;
  }}

  .btn:hover {{
    border-color: var(--accent);
    color: var(--accent);
  }}

  .btn.active {{
    background: var(--accent);
    color: #ffffff;
    border-color: var(--accent);
  }}

  /* Hero Price & 52W Range */
  .hero-grid {{
    display: grid;
    grid-template-columns: 1.35fr 1fr;
    gap: 14px;
    align-items: stretch;
  }}

  @media (max-width: 980px) {{
    .hero-grid {{
      grid-template-columns: 1fr;
    }}
  }}

  .price-line {{
    display: flex;
    align-items: baseline;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 6px;
  }}

  .current-price {{
    font-size: 36px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
  }}

  .delta-pill {{
    font-size: 14px;
    font-weight: 700;
    padding: 3px 9px;
    border-radius: 8px;
    font-variant-numeric: tabular-nums;
  }}

  .delta-pill.pos {{
    background: var(--pos-soft);
    color: var(--pos);
  }}

  .delta-pill.neg {{
    background: var(--neg-soft);
    color: var(--neg);
  }}

  .meta-line {{
    font-size: 12px;
    color: var(--text-sub);
    font-variant-numeric: tabular-nums;
  }}

  .w52-box {{
    background: var(--bg-card-2);
    border: 1px solid var(--border-soft);
    border-radius: 10px;
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 10px;
  }}

  .w52-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 12px;
  }}

  .w52-title {{
    font-weight: 700;
    color: var(--text-main);
  }}

  .w52-pct {{
    color: var(--accent);
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }}

  .range-track {{
    position: relative;
    height: 8px;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--neg) 0%, var(--warn) 50%, var(--pos) 100%);
    margin: 8px 0;
  }}

  .range-thumb {{
    position: absolute;
    top: 50%;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: #ffffff;
    border: 3px solid var(--accent);
    transform: translate(-50%, -50%);
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.45);
  }}

  .w52-ends {{
    display: flex;
    justify-content: space-between;
    font-size: 12px;
    color: var(--text-sub);
    font-variant-numeric: tabular-nums;
  }}

  /* 4 Summary Cards */
  .stats-4 {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
  }}

  @media (max-width: 1120px) {{
    .stats-4 {{
      grid-template-columns: repeat(2, 1fr);
    }}
  }}

  @media (max-width: 620px) {{
    .stats-4 {{
      grid-template-columns: 1fr;
    }}
  }}

  .metric-card {{
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}

  .metric-label {{
    font-size: 12px;
    color: var(--text-sub);
    font-weight: 600;
  }}

  .metric-big {{
    font-size: 24px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
  }}

  .metric-sub {{
    font-size: 12px;
    color: var(--text-sub);
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-variant-numeric: tabular-nums;
  }}

  .ma-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 12px;
    padding: 3px 0;
    border-bottom: 1px dashed var(--border-soft);
    font-variant-numeric: tabular-nums;
  }}

  .ma-row:last-child {{
    border-bottom: none;
  }}

  .ma-dev-badge {{
    font-size: 11px;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 5px;
  }}

  .pos-txt {{ color: var(--pos); }}
  .neg-txt {{ color: var(--neg); }}
  .pos-bg {{ background: var(--pos-soft); color: var(--pos); }}
  .neg-bg {{ background: var(--neg-soft); color: var(--neg); }}

  /* Main Chart Toolbar */
  .section-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 10px;
  }}

  .section-title {{
    font-size: 15px;
    font-weight: 700;
  }}

  .section-sub {{
    font-size: 12px;
    color: var(--text-sub);
    font-variant-numeric: tabular-nums;
  }}

  .toolbar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 12px;
    padding-bottom: 10px;
    border-bottom: 1px solid var(--border-soft);
  }}

  .preset-group, .date-group, .overlay-group {{
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }}

  .preset-btn {{
    padding: 4px 10px;
    font-size: 12px;
    border-radius: 6px;
    border: 1px solid var(--border-soft);
    background: var(--bg-input);
    color: var(--text-sub);
    cursor: pointer;
    font-weight: 600;
  }}

  .preset-btn.active {{
    background: var(--accent);
    color: #ffffff;
    border-color: var(--accent);
  }}

  .date-input {{
    background: var(--bg-input);
    color: var(--text-main);
    border: 1px solid var(--border-soft);
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }}

  .toggle-chip {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 9px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    border: 1px solid var(--border-soft);
    background: var(--bg-input);
    color: var(--text-sub);
    cursor: pointer;
    user-select: none;
  }}

  .toggle-chip.on {{
    color: var(--text-main);
    border-color: var(--accent);
    background: var(--accent-soft);
  }}

  .dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
  }}

  .chart-wrap {{
    position: relative;
    width: 100%;
  }}

  canvas {{
    display: block;
    width: 100%;
    border-radius: 8px;
  }}

  .chart-hint {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    font-size: 11px;
    color: var(--text-muted);
    margin-top: 6px;
  }}

  /* Period 5 Cards */
  .stats-5 {{
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 10px;
    margin-top: 12px;
  }}

  @media (max-width: 1100px) {{
    .stats-5 {{
      grid-template-columns: repeat(2, 1fr);
    }}
  }}

  .mini-card {{
    background: var(--bg-card-2);
    border: 1px solid var(--border-soft);
    border-radius: 10px;
    padding: 11px 13px;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }}

  .mini-label {{
    font-size: 11px;
    color: var(--text-sub);
  }}

  .mini-val {{
    font-size: 17px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
  }}

  .mini-sub {{
    font-size: 11px;
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
  }}

  .seg-group {{
    display: inline-flex;
    background: var(--bg-input);
    border: 1px solid var(--border-soft);
    border-radius: 8px;
    padding: 2px;
    gap: 2px;
  }}

  .seg-btn {{
    border: none;
    background: transparent;
    color: var(--text-sub);
    padding: 5px 10px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }}

  .seg-btn.active {{
    background: var(--accent);
    color: #ffffff;
  }}

  /* Bottom 2-Column Analytical Tables */
  .tables-2 {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
  }}

  @media (max-width: 1060px) {{
    .tables-2 {{
      grid-template-columns: 1fr;
    }}
  }}

  .table-scroll {{
    width: 100%;
    overflow-x: auto;
  }}

  table.data-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }}

  table.data-table th {{
    text-align: right;
    color: var(--text-muted);
    font-weight: 600;
    padding: 8px 10px;
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
  }}

  table.data-table th:first-child,
  table.data-table td:first-child {{
    text-align: left;
  }}

  table.data-table td {{
    text-align: right;
    padding: 9px 10px;
    border-bottom: 1px solid var(--border-soft);
    white-space: nowrap;
  }}

  table.data-table tbody tr:last-child td {{
    border-bottom: none;
  }}

  table.data-table tbody tr:hover {{
    background: var(--bg-row-hover);
  }}

  .code-tag {{
    color: var(--text-muted);
    font-size: 11px;
    margin-left: 3px;
  }}

  .ret-cell {{
    display: inline-flex;
    align-items: center;
    justify-content: flex-end;
    gap: 6px;
  }}

  .mini-bar-wrap {{
    width: 34px;
    height: 4px;
    border-radius: 999px;
    background: var(--border-soft);
    overflow: hidden;
    display: inline-block;
  }}

  .mini-bar-fill {{
    height: 100%;
    border-radius: 999px;
  }}
</style>
</head>
<body>
<div class="container">
  <!-- Top Bar -->
  <div class="card topbar">
    <div class="brand-row">
      <div class="brand-title" id="brandTitle">NASDAQ Composite (^IXIC) 多维走势看板</div>
      <span class="regime-badge" id="regimeBadge">加载中</span>
      <span class="demo-tag" id="demoBadge" style="display:none;">离线演示数据</span>
    </div>
    <div class="top-controls">
      <div id="symbolSwitcher" style="display:flex;gap:6px;flex-wrap:wrap;"></div>
      <button class="btn" id="themeBtn" type="button">切换浅色/深色</button>
    </div>
  </div>

  <!-- Hero Price + 52W Range -->
  <div class="hero-grid">
    <div class="card">
      <div class="price-line">
        <div class="current-price" id="currentPrice">--</div>
        <div class="delta-pill" id="dailyDelta">--</div>
      </div>
      <div class="meta-line" id="metaLine">--</div>
    </div>

    <div class="w52-box">
      <div class="w52-header">
        <span class="w52-title">52周波动区间位置</span>
        <span class="w52-pct" id="w52PosText">--</span>
      </div>
      <div class="range-track">
        <div class="range-thumb" id="w52Thumb" style="left: 50%;"></div>
      </div>
      <div class="w52-ends">
        <span id="w52LowText">低点 --</span>
        <span id="w52HighText">高点 --</span>
      </div>
    </div>
  </div>

  <!-- 3 Peak Cards + MA / Vol Card -->
  <div class="stats-4">
    <div class="metric-card">
      <div class="metric-label">距历史最高点（盘中）</div>
      <div class="metric-big neg-txt" id="athIntraPct">--</div>
      <div class="metric-sub" id="athIntraDetail"></div>
    </div>

    <div class="metric-card">
      <div class="metric-label">距历史最高点（收盘）</div>
      <div class="metric-big neg-txt" id="athClosePct">--</div>
      <div class="metric-sub" id="athCloseDetail"></div>
    </div>

    <div class="metric-card">
      <div class="metric-label">距 52 周最高点</div>
      <div class="metric-big neg-txt" id="w52HighPct">--</div>
      <div class="metric-sub" id="w52HighDetail"></div>
    </div>

    <div class="metric-card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span class="metric-label">均线偏离 &amp; 波动率</span>
        <span class="metric-label" id="vol1yText" style="font-weight:700;">1Y波动率: --</span>
      </div>
      <div id="maRows"></div>
    </div>
  </div>

  <!-- Main Price Chart + Navigator + 5 Period Cards -->
  <div class="card">
    <div class="section-head">
      <div class="section-title">指数价格走势与关键均线 / 高点参考</div>
      <div class="section-sub" id="rangeSummaryLine">--</div>
    </div>

    <div class="toolbar">
      <div class="preset-group" id="presetGroup">
        <button class="preset-btn" data-preset="1M" type="button">1M</button>
        <button class="preset-btn" data-preset="3M" type="button">3M</button>
        <button class="preset-btn" data-preset="6M" type="button">6M</button>
        <button class="preset-btn" data-preset="YTD" type="button">YTD</button>
        <button class="preset-btn active" data-preset="1Y" type="button">1Y</button>
        <button class="preset-btn" data-preset="3Y" type="button">3Y</button>
        <button class="preset-btn" data-preset="5Y" type="button">5Y</button>
        <button class="preset-btn" data-preset="MAX" type="button">MAX</button>
      </div>

      <div class="date-group">
        <input class="date-input" type="date" id="startDateInput" />
        <span style="color:var(--text-muted);font-size:12px;">~</span>
        <input class="date-input" type="date" id="endDateInput" />
        <button class="preset-btn active" id="applyDateBtn" type="button">应用</button>
        <button class="preset-btn" id="resetAllBtn" type="button">全部</button>
      </div>

      <div class="overlay-group" id="overlayGroup">
        <button class="toggle-chip on" data-key="extremes" type="button"><span class="dot" style="background:var(--ext-line);"></span>区间高低</button>
        <button class="toggle-chip on" data-key="ma20" type="button"><span class="dot" style="background:var(--ma20);"></span>MA20</button>
        <button class="toggle-chip on" data-key="ma50" type="button"><span class="dot" style="background:var(--ma50);"></span>MA50</button>
        <button class="toggle-chip on" data-key="ma200" type="button"><span class="dot" style="background:var(--ma200);"></span>MA200</button>
        <button class="toggle-chip on" data-key="athLine" type="button"><span class="dot" style="background:var(--ath-line);"></span>历史高点线</button>
        <button class="toggle-chip on" data-key="w52Line" type="button"><span class="dot" style="background:var(--w52-line);"></span>52周高点线</button>
      </div>
    </div>

    <div class="chart-wrap">
      <canvas id="mainChart" height="390"></canvas>
      <div style="margin-top:8px;">
        <canvas id="navChart" height="76"></canvas>
      </div>
    </div>

    <div class="chart-hint">
      <span>操作提示：拖动下方缩略图蓝色框或左右手柄调整日期范围，或在走势图上左键拖拽平移、滚轮缩放（双击缩略图恢复全历史）</span>
      <span id="activeWindowLabel">当前选中: --</span>
    </div>

    <div class="stats-5">
      <div class="mini-card">
        <div class="mini-label">所选区间涨跌</div>
        <div class="mini-val" id="pReturnVal">--</div>
        <div class="mini-sub" id="pReturnSub">--</div>
      </div>
      <div class="mini-card">
        <div class="mini-label">区间最高点（盘中）</div>
        <div class="mini-val" id="pHighVal">--</div>
        <div class="mini-sub" id="pHighSub">--</div>
      </div>
      <div class="mini-card">
        <div class="mini-label">区间最低点（盘中）</div>
        <div class="mini-val" id="pLowVal">--</div>
        <div class="mini-sub" id="pLowSub">--</div>
      </div>
      <div class="mini-card">
        <div class="mini-label">区间内最大回撤</div>
        <div class="mini-val neg-txt" id="pDdVal">--</div>
        <div class="mini-sub" id="pDdSub">--</div>
      </div>
      <div class="mini-card">
        <div class="mini-label">区间年化波动率</div>
        <div class="mini-val" id="pVolVal">--</div>
        <div class="mini-sub" id="pVolSub">--</div>
      </div>
    </div>
  </div>

  <!-- Underwater Drawdown Chart -->
  <div class="card">
    <div class="section-head">
      <div>
        <div class="section-title">水下回撤深度走势（Underwater Drawdown）</div>
        <div class="section-sub">实时展示所选时间区间内相对区间前高的回撤深度（虚线为 -5% / -10% 调整 / -20% 熊市参考线）</div>
      </div>
      <div class="seg-group" id="ddModeGroup">
        <button class="seg-btn active" data-mode="window" type="button">相对所选区间高点</button>
        <button class="seg-btn" data-mode="ath" type="button">相对当时历史总高点</button>
      </div>
    </div>
    <div class="chart-wrap">
      <canvas id="ddChart" height="215"></canvas>
    </div>
  </div>

  <!-- Bottom 2-Column Analytical Tables -->
  <div class="tables-2">
    <div class="card">
      <div class="section-head">
        <div>
          <div class="section-title">多周期涨跌幅与期间回撤</div>
          <div class="section-sub">对比不同时间窗口下的收益、区间极值与距期间高点回撤</div>
        </div>
      </div>
      <div class="table-scroll">
        <table class="data-table">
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
    </div>

    <div class="card">
      <div class="section-head">
        <div>
          <div class="section-title">近年年度收益与年内最大回撤</div>
          <div class="section-sub">评估当前回撤幅度在近年历史波动中的所处水平</div>
        </div>
      </div>
      <div class="table-scroll">
        <table class="data-table">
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
    </div>
  </div>
</div>

<script>
(function() {{
  const REPORTS = {data_json};
  const IS_DEMO = {demo_flag};

  let activeIdx = 0;
  let startIdx = 0;
  let endIdx = 0;
  let activePreset = "1Y";
  let ddMode = "window";
  const overlays = {{
    extremes: true,
    ma20: true,
    ma50: true,
    ma200: true,
    athLine: true,
    w52Line: true,
  }};

  let hoverIdx = null;
  let ddHoverIdx = null;
  let dragState = null;

  const mainCanvas = document.getElementById("mainChart");
  const navCanvas = document.getElementById("navChart");
  const ddCanvas = document.getElementById("ddChart");

  function cssVar(name) {{
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }}

  function fmtNum(v, dec = 2) {{
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "--";
    return Number(v).toLocaleString("en-US", {{
      minimumFractionDigits: dec,
      maximumFractionDigits: dec,
    }});
  }}

  function fmtPct(v, dec = 2) {{
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "--";
    const n = Number(v);
    return `${{n >= 0 ? "+" : ""}}${{n.toFixed(dec)}}%`;
  }}

  function fmtVol(v) {{
    const n = Number(v || 0);
    if (!Number.isFinite(n) || n <= 0) return "--";
    if (n >= 1e9) return `${{(n / 1e9).toFixed(2)}}B`;
    if (n >= 1e6) return `${{(n / 1e6).toFixed(2)}}M`;
    if (n >= 1e3) return `${{(n / 1e3).toFixed(1)}}K`;
    return String(Math.round(n));
  }}

  function calcSMA(closes, win) {{
    const out = new Array(closes.length).fill(null);
    if (closes.length < win) return out;
    let sum = 0;
    for (let i = 0; i < closes.length; i++) {{
      sum += closes[i];
      if (i >= win) sum -= closes[i - win];
      if (i >= win - 1) out[i] = sum / win;
    }}
    return out;
  }}

  function subtractMonths(isoStr, months) {{
    const [y, m, d] = isoStr.split("-").map(Number);
    const total = y * 12 + (m - 1) - months;
    const ny = Math.floor(total / 12);
    const nm = ((total % 12) + 12) % 12 + 1;
    const maxDay = new Date(ny, nm, 0).getDate();
    const nd = Math.min(d, maxDay);
    return `${{String(ny).padStart(4, "0")}}-${{String(nm).padStart(2, "0")}}-${{String(nd).padStart(2, "0")}}`;
  }}

  function applyPreset(preset) {{
    const bars = REPORTS[activeIdx].bars;
    if (!bars.length) return;
    activePreset = preset;
    document.querySelectorAll("#presetGroup .preset-btn").forEach((b) => {{
      b.classList.toggle("active", b.dataset.preset === preset);
    }});

    const lastDate = bars[bars.length - 1].date;
    let targetIso = bars[0].date;
    if (preset === "1M") targetIso = subtractMonths(lastDate, 1);
    else if (preset === "3M") targetIso = subtractMonths(lastDate, 3);
    else if (preset === "6M") targetIso = subtractMonths(lastDate, 6);
    else if (preset === "YTD") targetIso = `${{lastDate.slice(0, 4)}}-01-01`;
    else if (preset === "1Y") targetIso = subtractMonths(lastDate, 12);
    else if (preset === "3Y") targetIso = subtractMonths(lastDate, 36);
    else if (preset === "5Y") targetIso = subtractMonths(lastDate, 60);
    else if (preset === "MAX") targetIso = bars[0].date;

    let idx = bars.findIndex((b) => b.date >= targetIso);
    if (idx < 0) idx = 0;
    startIdx = idx;
    endIdx = bars.length - 1;
    syncDateInputs();
    renderAll();
  }}

  function syncDateInputs() {{
    const bars = REPORTS[activeIdx].bars;
    if (!bars.length) return;
    document.getElementById("startDateInput").value = bars[startIdx].date;
    document.getElementById("endDateInput").value = bars[endIdx].date;
    document.getElementById("activeWindowLabel").textContent =
      `当前选中: ${{bars[startIdx].date}} ~ ${{bars[endIdx].date}} (${{endIdx - startIdx + 1}} 根K线)`;
  }}

  function renderHeaderAndCards() {{
    const rep = REPORTS[activeIdx];
    document.title = `${{rep.name}} (${{rep.symbol}}) 多维走势看板`;
    document.getElementById("brandTitle").textContent = `${{rep.name}} (${{rep.symbol}}) 多维走势看板`;
    document.getElementById("demoBadge").style.display = IS_DEMO ? "inline-block" : "none";

    const badge = document.getElementById("regimeBadge");
    badge.textContent = rep.regime_label;
    badge.className = `regime-badge ${{rep.regime_level || ""}}`;

    document.getElementById("currentPrice").textContent = fmtNum(rep.current_price, 2);
    const deltaEl = document.getElementById("dailyDelta");
    if (rep.daily_change_points !== null && rep.daily_change_pct !== null) {{
      const isPos = rep.daily_change_points >= 0;
      deltaEl.textContent = `${{isPos ? "+" : ""}}${{fmtNum(rep.daily_change_points, 2)}} (${{fmtPct(rep.daily_change_pct, 2)}})`;
      deltaEl.className = `delta-pill ${{isPos ? "pos" : "neg"}}`;
    }} else {{
      deltaEl.textContent = "--";
      deltaEl.className = "delta-pill";
    }}

    const firstD = rep.bars.length ? rep.bars[0].date : "--";
    const lastD = rep.bars.length ? rep.bars[rep.bars.length - 1].date : "--";
    const prevStr = rep.previous_close !== null ? fmtNum(rep.previous_close, 2) : "--";
    document.getElementById("metaLine").textContent =
      `数据时间: ${{rep.market_time_utc}} | 数据粒度: ${{rep.data_granularity}} | 历史跨度: ${{firstD}} ~ ${{lastD}} (${{rep.bars.length.toLocaleString()}} 个交易日) | 前收: ${{prevStr}}`;

    // 52W range
    const posPct = Number(rep.week_52_position_pct || 0);
    document.getElementById("w52PosText").textContent = `位于 52 周区间的 ${{posPct.toFixed(1)}}% 分位`;
    document.getElementById("w52Thumb").style.left = `${{Math.max(0, Math.min(100, posPct))}}%`;
    const lowDiffPct = rep.week_52_low > 0 ? ((rep.current_price / rep.week_52_low) - 1.0) * 100.0 : 0;
    document.getElementById("w52LowText").textContent =
      `低点 ${{fmtNum(rep.week_52_low, 2)}} (${{fmtPct(lowDiffPct, 2)}})`;
    document.getElementById("w52HighText").textContent =
      `高点 ${{fmtNum(rep.week_52_high.peak_price, 2)}} (${{fmtPct(rep.week_52_high.drawdown_pct, 2)}})`;

    // 3 Peak cards
    function fillPeakCard(prefix, pk) {{
      document.getElementById(`${{prefix}}Pct`).textContent = fmtPct(pk.drawdown_pct, 2);
      const dtStr = pk.peak_date ? ` (${{pk.peak_date}})` : "";
      document.getElementById(`${{prefix}}Detail`).innerHTML =
        `<span>最高: ${{fmtNum(pk.peak_price, 2)}}${{dtStr}}</span>` +
        `<span>点数差: ${{pk.points_diff >= 0 ? "+" : ""}}${{fmtNum(pk.points_diff, 2)}} 点</span>` +
        `<span>回本需涨: +${{Number(pk.recovery_needed_pct).toFixed(2)}}%</span>`;
    }}
    fillPeakCard("athIntra", rep.intraday_ath);
    fillPeakCard("athClose", rep.closing_ath);
    fillPeakCard("w52High", rep.week_52_high);

    // MA & Vol card
    document.getElementById("vol1yText").textContent =
      rep.annualized_volatility_1y_pct !== null
        ? `1Y波动率: ${{Number(rep.annualized_volatility_1y_pct).toFixed(2)}}%`
        : "1Y波动率: --";

    const maContainer = document.getElementById("maRows");
    maContainer.innerHTML = "";
    (rep.moving_averages || []).forEach((ma) => {{
      const isAbove = ma.deviation_pct >= 0;
      const row = document.createElement("div");
      row.className = "ma-row";
      row.innerHTML =
        `<span><strong>MA${{ma.window}}</strong>: ${{fmtNum(ma.value, 2)}}</span>` +
        `<span class="ma-dev-badge ${{isAbove ? "pos-bg" : "neg-bg"}}">${{fmtPct(ma.deviation_pct, 2)}}</span>`;
      maContainer.appendChild(row);
    }});
  }}

  function renderTables() {{
    const rep = REPORTS[activeIdx];

    const pBody = document.getElementById("periodTableBody");
    pBody.innerHTML = "";
    const periods = rep.period_metrics || [];
    const maxAbsRet = Math.max(10, ...periods.map((p) => Math.abs(Number(p.return_pct || 0))));

    periods.forEach((p) => {{
      const ret = Number(p.return_pct || 0);
      const isPos = ret >= 0;
      const barPct = Math.min(100, Math.round((Math.abs(ret) / maxAbsRet) * 100));
      const tr = document.createElement("tr");
      tr.innerHTML =
        `<td><strong>${{p.label}}</strong> <span class="code-tag">(${{p.code}})</span></td>` +
        `<td><span class="ret-cell"><span class="mini-bar-wrap"><span class="mini-bar-fill" style="width:${{barPct}}%;background:${{isPos ? "var(--pos)" : "var(--neg)"}};"></span></span><strong class="${{isPos ? "pos-txt" : "neg-txt"}}">${{fmtPct(ret, 2)}}</strong></span></td>` +
        `<td>${{fmtNum(p.period_low, 2)}}</td>` +
        `<td>${{fmtNum(p.period_high, 2)}}</td>` +
        `<td class="neg-txt"><strong>${{fmtPct(p.drawdown_from_high_pct, 2)}}</strong></td>`;
      pBody.appendChild(tr);
    }});

    const aBody = document.getElementById("annualTableBody");
    aBody.innerHTML = "";
    const annuals = [...(rep.annual_metrics || [])].reverse();
    annuals.forEach((a) => {{
      const ret = Number(a.return_pct || 0);
      const isPos = ret >= 0;
      const tr = document.createElement("tr");
      tr.innerHTML =
        `<td><strong>${{a.year}}</strong></td>` +
        `<td class="${{isPos ? "pos-txt" : "neg-txt"}}"><strong>${{fmtPct(ret, 2)}}</strong></td>` +
        `<td class="neg-txt"><strong>${{fmtPct(a.max_drawdown_pct, 2)}}</strong></td>` +
        `<td>${{fmtNum(a.year_end_close, 2)}}</td>`;
      aBody.appendChild(tr);
    }});
  }}

  function renderPeriodStats() {{
    const bars = REPORTS[activeIdx].bars;
    const slice = bars.slice(startIdx, endIdx + 1);
    if (!slice.length) return;

    const basePrice = startIdx > 0 ? bars[startIdx - 1].close : slice[0].open;
    const lastPrice = slice[slice.length - 1].close;
    const retPct = basePrice > 0 ? ((lastPrice / basePrice) - 1.0) * 100.0 : 0.0;
    const diffPts = lastPrice - basePrice;

    let highBar = slice[0];
    let lowBar = slice[0];
    for (const b of slice) {{
      if (b.high > highBar.high) highBar = b;
      if (b.low < lowBar.low) lowBar = b;
    }}

    const lastHighDd = highBar.high > 0 ? ((lastPrice / highBar.high) - 1.0) * 100.0 : 0.0;
    const lowRebound = lowBar.low > 0 ? ((lastPrice / lowBar.low) - 1.0) * 100.0 : 0.0;

    let runPeak = basePrice > 0 ? basePrice : slice[0].close;
    let maxDd = 0.0;
    let ddPeakBar = null;
    let ddTroughBar = slice[0];
    for (const b of slice) {{
      if (b.close > runPeak) {{
        runPeak = b.close;
        ddPeakBar = b;
      }}
      const dd = runPeak > 0 ? ((b.close / runPeak) - 1.0) * 100.0 : 0.0;
      if (dd < maxDd) {{
        maxDd = dd;
        ddTroughBar = b;
      }}
    }}

    const rets = [];
    for (let i = 1; i < slice.length; i++) {{
      if (slice[i - 1].close > 0) rets.push((slice[i].close / slice[i - 1].close) - 1.0);
    }}
    let annVolText = "--";
    if (rets.length >= 5) {{
      const mean = rets.reduce((a, b) => a + b, 0) / rets.length;
      const variance = rets.reduce((a, b) => a + (b - mean) ** 2, 0) / (rets.length - 1);
      annVolText = `${{(Math.sqrt(variance) * Math.sqrt(252) * 100).toFixed(2)}}%`;
    }}

    const retEl = document.getElementById("pReturnVal");
    retEl.textContent = fmtPct(retPct, 2);
    retEl.className = `mini-val ${{retPct >= 0 ? "pos-txt" : "neg-txt"}}`;
    document.getElementById("pReturnSub").textContent =
      `点数: ${{diffPts >= 0 ? "+" : ""}}${{fmtNum(diffPts, 2)}} (${{fmtNum(basePrice, 2)}} → ${{fmtNum(lastPrice, 2)}})`;

    document.getElementById("pHighVal").textContent = fmtNum(highBar.high, 2);
    document.getElementById("pHighSub").textContent =
      `日期: ${{highBar.date}} | 末日距高点: ${{fmtPct(lastHighDd, 2)}}`;

    document.getElementById("pLowVal").textContent = fmtNum(lowBar.low, 2);
    document.getElementById("pLowSub").textContent =
      `日期: ${{lowBar.date}} | 末日距低点: ${{fmtPct(lowRebound, 2)}}`;

    document.getElementById("pDdVal").textContent = fmtPct(maxDd, 2);
    const pkDate = ddPeakBar ? ddPeakBar.date : slice[0].date;
    document.getElementById("pDdSub").textContent = `高-低: ${{pkDate}} ~ ${{ddTroughBar.date}}`;

    document.getElementById("pVolVal").textContent = annVolText;
    document.getElementById("pVolSub").textContent = `样本: ${{slice.length}} 个交易日`;

    document.getElementById("rangeSummaryLine").textContent =
      `区间: ${{slice[0].date}} ~ ${{slice[slice.length - 1].date}} (${{slice.length}} 个交易日) | ` +
      `区间涨跌: ${{fmtPct(retPct, 2)}} | 最高 ${{fmtNum(highBar.high, 0)}} / 最低 ${{fmtNum(lowBar.low, 0)}} | 末日距区间高点: ${{fmtPct(lastHighDd, 2)}}`;
  }}

  function setupCanvas(canvas, cssHeight) {{
    const dpr = window.devicePixelRatio || 1;
    const width = canvas.parentElement.clientWidth || 900;
    canvas.style.height = `${{cssHeight}}px`;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(cssHeight * dpr);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return {{ ctx, width, height: cssHeight }};
  }}

  function drawMainChart() {{
    const rep = REPORTS[activeIdx];
    const bars = rep.bars;
    if (!bars.length) return;

    const {{ ctx, width, height }} = setupCanvas(mainCanvas, 390);
    const padL = 12;
    const padR = 72;
    const padT = 22;
    const padB = 26;
    const plotW = Math.max(40, width - padL - padR);
    const plotH = Math.max(40, height - padT - padB);

    const closesAll = bars.map((b) => b.close);
    const ma20All = calcSMA(closesAll, 20);
    const ma50All = calcSMA(closesAll, 50);
    const ma200All = calcSMA(closesAll, 200);

    const slice = bars.slice(startIdx, endIdx + 1);
    let minVal = Infinity;
    let maxVal = -Infinity;
    let maxBarLocal = 0;
    let minBarLocal = 0;
    let slicePeakHigh = -Infinity;

    slice.forEach((b, i) => {{
      if (b.low < minVal) {{ minVal = b.low; minBarLocal = i; }}
      if (b.high > maxVal) {{ maxVal = b.high; maxBarLocal = i; }}
      if (b.high > slicePeakHigh) slicePeakHigh = b.high;
      if (overlays.ma20 && ma20All[startIdx + i] !== null) {{
        minVal = Math.min(minVal, ma20All[startIdx + i]);
        maxVal = Math.max(maxVal, ma20All[startIdx + i]);
      }}
      if (overlays.ma50 && ma50All[startIdx + i] !== null) {{
        minVal = Math.min(minVal, ma50All[startIdx + i]);
        maxVal = Math.max(maxVal, ma50All[startIdx + i]);
      }}
      if (overlays.ma200 && ma200All[startIdx + i] !== null) {{
        minVal = Math.min(minVal, ma200All[startIdx + i]);
        maxVal = Math.max(maxVal, ma200All[startIdx + i]);
      }}
    }});

    if (!Number.isFinite(minVal) || !Number.isFinite(maxVal) || maxVal <= minVal) {{
      minVal = 0;
      maxVal = 100;
    }}

    // Auto-scale Y axis strictly to active slice range + padding
    const padY = (maxVal - minVal) * 0.08;
    minVal -= padY;
    maxVal += padY;

    const xOf = (i) => padL + (slice.length <= 1 ? plotW / 2 : (i / (slice.length - 1)) * plotW);
    const yOf = (v) => padT + (1 - (v - minVal) / (maxVal - minVal)) * plotH;

    // Grid lines & right Y axis
    ctx.strokeStyle = cssVar("--grid");
    ctx.lineWidth = 1;
    ctx.font = "11px monospace";
    ctx.fillStyle = cssVar("--text-muted");
    ctx.textAlign = "left";

    const yTicks = 6;
    for (let t = 0; t <= yTicks; t++) {{
      const val = minVal + ((maxVal - minVal) * t) / yTicks;
      const y = yOf(val);
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(padL + plotW, y);
      ctx.stroke();
      ctx.fillText(fmtNum(val, 0), padL + plotW + 6, y + 4);
    }}

    // X axis dates
    ctx.textAlign = "center";
    const xTicks = Math.min(6, slice.length);
    for (let t = 0; t < xTicks; t++) {{
      const idx = xTicks === 1 ? 0 : Math.round((t / (xTicks - 1)) * (slice.length - 1));
      ctx.fillText(slice[idx].date, xOf(idx), height - 7);
    }}

    // Reference lines: ATH & 52W High (only drawn inside axis if within [minVal, maxVal])
    function drawRefLine(price, color, label, offsetY = -5) {{
      if (price < minVal || price > maxVal) return;
      const y = yOf(price);
      ctx.save();
      ctx.setLineDash([5, 4]);
      ctx.strokeStyle = color;
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(padL + plotW, y);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = color;
      ctx.font = "11px sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(`${{label}} ${{fmtNum(price, 0)}}`, padL + plotW - 6, y + offsetY);
      ctx.restore();
    }}

    if (overlays.athLine) drawRefLine(rep.intraday_ath.peak_price, cssVar("--ath-line"), "全历史ATH", -5);
    if (overlays.w52Line) {{
      const sameAsAth = Math.abs(rep.week_52_high.peak_price - rep.intraday_ath.peak_price) < 0.01;
      if (!sameAsAth) {{
        drawRefLine(rep.week_52_high.peak_price, cssVar("--w52-line"), "52周高点", 12);
      }}
    }}

    // Moving averages
    function drawLineSeries(arr, color, width) {{
      ctx.save();
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.beginPath();
      let started = false;
      for (let i = 0; i < slice.length; i++) {{
        const v = arr[startIdx + i];
        if (v === null || v === undefined) continue;
        const x = xOf(i);
        const y = yOf(v);
        if (!started) {{ ctx.moveTo(x, y); started = true; }}
        else ctx.lineTo(x, y);
      }}
      ctx.stroke();
      ctx.restore();
    }}

    if (overlays.ma200) drawLineSeries(ma200All, cssVar("--ma200"), 1.5);
    if (overlays.ma50) drawLineSeries(ma50All, cssVar("--ma50"), 1.5);
    if (overlays.ma20) drawLineSeries(ma20All, cssVar("--ma20"), 1.5);

    // Close price line
    ctx.save();
    ctx.strokeStyle = cssVar("--accent");
    ctx.lineWidth = 2.1;
    ctx.beginPath();
    slice.forEach((b, i) => {{
      const x = xOf(i);
      const y = yOf(b.close);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }});
    ctx.stroke();
    ctx.restore();

    // Top-left out-of-range ATH note if ATH > maxVal
    let topLeftTextY = padT + 12;
    if (overlays.athLine && rep.intraday_ath.peak_price > maxVal) {{
      ctx.save();
      ctx.fillStyle = cssVar("--ath-line");
      ctx.font = "11px sans-serif";
      ctx.textAlign = "left";
      ctx.fillText(
        `全历史ATH ${{fmtNum(rep.intraday_ath.peak_price, 0)}} (高于当前区间范围)`,
        padL + 6,
        topLeftTextY
      );
      ctx.restore();
      topLeftTextY += 15;
    }}

    // Extremes horizontal dashed lines + markers
    if (overlays.extremes && slice.length > 0) {{
      const hiB = slice[maxBarLocal];
      const hx = xOf(maxBarLocal);
      const hy = yOf(hiB.high);
      const extColor = cssVar("--ext-line");

      ctx.save();
      ctx.setLineDash([3, 3]);
      ctx.strokeStyle = extColor;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(padL, hy);
      ctx.lineTo(padL + plotW, hy);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.fillStyle = extColor;
      ctx.beginPath();
      ctx.arc(hx, hy, 4, 0, Math.PI * 2);
      ctx.fill();
      ctx.font = "11px sans-serif";
      ctx.textAlign = "left";
      ctx.fillText(`区间最高 ${{fmtNum(hiB.high, 0)}} (${{hiB.date}})`, padL + 6, Math.max(topLeftTextY, hy - 5));

      const loB = slice[minBarLocal];
      const lx = xOf(minBarLocal);
      const ly = yOf(loB.low);
      ctx.setLineDash([3, 3]);
      ctx.beginPath();
      ctx.moveTo(padL, ly);
      ctx.lineTo(padL + plotW, ly);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.beginPath();
      ctx.arc(lx, ly, 4, 0, Math.PI * 2);
      ctx.fill();
      ctx.textAlign = "right";
      ctx.fillText(`区间最低 ${{fmtNum(loB.low, 0)}} (${{loB.date}})`, padL + plotW - 6, ly - 5);
      ctx.restore();
    }}

    // Hover crosshair + rich indicator tooltip
    if (hoverIdx !== null && hoverIdx >= startIdx && hoverIdx <= endIdx) {{
      const local = hoverIdx - startIdx;
      const b = slice[local];
      const x = xOf(local);
      const y = yOf(b.close);

      ctx.save();
      ctx.setLineDash([3, 3]);
      ctx.strokeStyle = cssVar("--crosshair");
      ctx.beginPath();
      ctx.moveTo(x, padT);
      ctx.lineTo(x, padT + plotH);
      ctx.moveTo(padL, y);
      ctx.lineTo(padL + plotW, y);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.fillStyle = cssVar("--accent");
      ctx.beginPath();
      ctx.arc(x, y, 4.5, 0, Math.PI * 2);
      ctx.fill();

      const rangeHighDd = slicePeakHigh > 0 ? ((b.close / slicePeakHigh) - 1.0) * 100.0 : 0.0;
      const m20 = ma20All[hoverIdx] != null ? fmtNum(ma20All[hoverIdx], 0) : "--";
      const m50 = ma50All[hoverIdx] != null ? fmtNum(ma50All[hoverIdx], 0) : "--";
      const m200 = ma200All[hoverIdx] != null ? fmtNum(ma200All[hoverIdx], 0) : "--";

      const rows = [
        ["收盘价", fmtNum(b.close, 2), cssVar("--text-main")],
        ["开/高/低", `${{fmtNum(b.open, 0)}} / ${{fmtNum(b.high, 0)}} / ${{fmtNum(b.low, 0)}}`, cssVar("--text-sub")],
        ["距所选区间高点", fmtPct(rangeHighDd, 2), rangeHighDd < 0 ? cssVar("--neg") : cssVar("--pos")],
        ["当时收盘ATH", fmtNum(b.running_close_ath, 2), cssVar("--accent")],
        ["距当时ATH回撤", fmtPct(b.drawdown_pct, 2), Number(b.drawdown_pct) < 0 ? cssVar("--neg") : cssVar("--pos")],
        ["MA20/50/200", `${{m20}} / ${{m50}} / ${{m200}}`, cssVar("--text-sub")],
        ["成交量", fmtVol(b.volume), cssVar("--text-main")],
      ];

      const boxW = 248;
      const boxH = 24 + rows.length * 17 + 8;
      const boxX = x + 14 + boxW > padL + plotW ? Math.max(padL + 4, x - boxW - 14) : x + 14;
      const boxY = Math.min(padT + plotH - boxH - 4, Math.max(padT + 4, y - boxH / 2));

      ctx.fillStyle = cssVar("--bg-card");
      ctx.strokeStyle = cssVar("--accent");
      ctx.lineWidth = 1.1;
      ctx.fillRect(boxX, boxY, boxW, boxH);
      ctx.strokeRect(boxX, boxY, boxW, boxH);

      ctx.font = "bold 12px monospace";
      ctx.fillStyle = cssVar("--text-main");
      ctx.textAlign = "left";
      ctx.fillText(b.date, boxX + 10, boxY + 17);

      ctx.strokeStyle = cssVar("--border-soft");
      ctx.beginPath();
      ctx.moveTo(boxX + 10, boxY + 22);
      ctx.lineTo(boxX + boxW - 10, boxY + 22);
      ctx.stroke();

      ctx.font = "11px monospace";
      rows.forEach(([k, v, col], idx) => {{
        const ry = boxY + 37 + idx * 17;
        ctx.fillStyle = cssVar("--text-sub");
        ctx.textAlign = "left";
        ctx.fillText(k, boxX + 10, ry);
        ctx.fillStyle = col;
        ctx.textAlign = "right";
        ctx.fillText(v, boxX + boxW - 10, ry);
      }});
      ctx.restore();
    }}
  }}

  function drawNavigatorChart() {{
    const bars = REPORTS[activeIdx].bars;
    if (!bars.length) return;
    const {{ ctx, width, height }} = setupCanvas(navCanvas, 76);
    const padL = 12;
    const padR = 72;
    const axisH = 18;
    const plotW = Math.max(40, width - padL - padR);
    const plotH = height - axisH - 6;

    let minV = Infinity;
    let maxV = -Infinity;
    for (const b of bars) {{
      if (b.close < minV) minV = b.close;
      if (b.close > maxV) maxV = b.close;
    }}
    if (maxV <= minV) {{ minV = 0; maxV = 100; }}

    const xFull = (i) => padL + (bars.length <= 1 ? 0 : (i / (bars.length - 1)) * plotW);
    const yFull = (v) => 4 + (1 - (v - minV) / (maxV - minV)) * (plotH - 6);

    ctx.strokeStyle = cssVar("--text-sub");
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    bars.forEach((b, i) => {{
      const x = xFull(i);
      const y = yFull(b.close);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }});
    ctx.stroke();

    const sx = xFull(startIdx);
    const ex = xFull(endIdx);

    ctx.fillStyle = cssVar("--nav-mask");
    ctx.fillRect(padL, 3, Math.max(0, sx - padL), plotH);
    ctx.fillRect(ex, 3, Math.max(0, padL + plotW - ex), plotH);

    ctx.strokeStyle = cssVar("--accent");
    ctx.lineWidth = 1.5;
    ctx.strokeRect(sx, 3, Math.max(4, ex - sx), plotH);

    ctx.fillStyle = cssVar("--accent");
    ctx.fillRect(sx - 3, 3 + plotH / 2 - 9, 6, 18);
    ctx.fillRect(ex - 3, 3 + plotH / 2 - 9, 6, 18);

    ctx.fillStyle = cssVar("--text-muted");
    ctx.font = "10px monospace";
    const tickCount = Math.min(7, bars.length);
    for (let t = 0; t < tickCount; t++) {{
      const idx = tickCount === 1 ? 0 : Math.round((t / (tickCount - 1)) * (bars.length - 1));
      const label = bars[idx].date.slice(0, 7);
      const x = xFull(idx);
      ctx.textAlign = t === 0 ? "left" : t === tickCount - 1 ? "right" : "center";
      ctx.fillText(label, x, height - 4);
    }}
  }}

  function drawUnderwaterChart() {{
    const bars = REPORTS[activeIdx].bars;
    const slice = bars.slice(startIdx, endIdx + 1);
    if (!slice.length) return;

    const {{ ctx, width, height }} = setupCanvas(ddCanvas, 215);
    const padL = 12;
    const padR = 72;
    const padT = 14;
    const padB = 24;
    const plotW = Math.max(40, width - padL - padR);
    const plotH = Math.max(30, height - padT - padB);

    let winPeak = slice[0].close;
    const ddSeries = slice.map((b) => {{
      if (ddMode === "ath") return Number(b.drawdown_pct);
      if (b.close > winPeak) winPeak = b.close;
      return winPeak > 0 ? ((b.close / winPeak) - 1.0) * 100.0 : 0.0;
    }});

    let minDd = Math.min(-22, ...ddSeries);
    minDd = Math.floor(minDd / 5) * 5;
    const maxDd = 0.0;

    const xOf = (i) => padL + (slice.length <= 1 ? plotW / 2 : (i / (slice.length - 1)) * plotW);
    const yOf = (d) => padT + ((maxDd - d) / (maxDd - minDd || 1)) * plotH;

    const refs = [
      {{ val: 0, tag: "" }},
      {{ val: -5, tag: "-5% 回调" }},
      {{ val: -10, tag: "-10% 调整" }},
      {{ val: -20, tag: "-20% 熊市" }},
    ];
    ctx.font = "11px monospace";
    refs.forEach((r) => {{
      if (r.val < minDd) return;
      const y = yOf(r.val);
      ctx.save();
      if (r.val !== 0) ctx.setLineDash([4, 4]);
      ctx.strokeStyle = r.val === 0 ? cssVar("--grid") : "rgba(244, 63, 94, 0.35)";
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(padL + plotW, y);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.fillStyle = cssVar("--text-muted");
      ctx.textAlign = "left";
      ctx.fillText(`${{r.val.toFixed(1)}}%`, padL + plotW + 6, y + 4);

      if (r.tag) {{
        ctx.fillStyle = "rgba(244, 63, 94, 0.72)";
        ctx.font = "10px sans-serif";
        ctx.fillText(r.tag, padL + 6, y - 4);
      }}
      ctx.restore();
    }});

    ctx.save();
    ctx.beginPath();
    ctx.moveTo(xOf(0), yOf(0));
    ddSeries.forEach((d, i) => ctx.lineTo(xOf(i), yOf(d)));
    ctx.lineTo(xOf(slice.length - 1), yOf(0));
    ctx.closePath();
    ctx.fillStyle = cssVar("--neg-soft");
    ctx.fill();

    ctx.beginPath();
    ddSeries.forEach((d, i) => {{
      const x = xOf(i);
      const y = yOf(d);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }});
    ctx.strokeStyle = cssVar("--neg");
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.restore();

    ctx.fillStyle = cssVar("--text-muted");
    ctx.font = "11px monospace";
    ctx.textAlign = "center";
    const xTicks = Math.min(6, slice.length);
    for (let t = 0; t < xTicks; t++) {{
      const idx = xTicks === 1 ? 0 : Math.round((t / (xTicks - 1)) * (slice.length - 1));
      ctx.fillText(slice[idx].date, xOf(idx), height - 6);
    }}

    if (ddHoverIdx !== null && ddHoverIdx >= 0 && ddHoverIdx < slice.length) {{
      const b = slice[ddHoverIdx];
      const ddVal = ddSeries[ddHoverIdx];
      const x = xOf(ddHoverIdx);
      const y = yOf(ddVal);

      ctx.save();
      ctx.setLineDash([3, 3]);
      ctx.strokeStyle = cssVar("--crosshair");
      ctx.beginPath();
      ctx.moveTo(x, padT);
      ctx.lineTo(x, padT + plotH);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.fillStyle = cssVar("--neg");
      ctx.beginPath();
      ctx.arc(x, y, 4, 0, Math.PI * 2);
      ctx.fill();

      const label = `${{b.date}} | 回撤 ${{fmtPct(ddVal, 2)}}`;
      ctx.font = "11px monospace";
      const tw = ctx.measureText(label).width + 14;
      const bx = x + 10 + tw > padL + plotW ? Math.max(padL + 4, x - tw - 10) : x + 10;
      ctx.fillStyle = cssVar("--bg-card");
      ctx.strokeStyle = cssVar("--neg");
      ctx.fillRect(bx, padT + 4, tw, 22);
      ctx.strokeRect(bx, padT + 4, tw, 22);
      ctx.fillStyle = cssVar("--text-main");
      ctx.textAlign = "left";
      ctx.fillText(label, bx + 7, padT + 19);
      ctx.restore();
    }}
  }}

  function renderAll() {{
    renderHeaderAndCards();
    renderTables();
    syncDateInputs();
    renderPeriodStats();
    drawMainChart();
    drawNavigatorChart();
    drawUnderwaterChart();
  }}

  function buildSymbolSwitcher() {{
    const box = document.getElementById("symbolSwitcher");
    box.innerHTML = "";
    REPORTS.forEach((r, idx) => {{
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `btn ${{idx === activeIdx ? "active" : ""}}`;
      btn.textContent = r.symbol;
      btn.addEventListener("click", () => {{
        activeIdx = idx;
        buildSymbolSwitcher();
        applyPreset(activePreset);
      }});
      box.appendChild(btn);
    }});
  }}

  document.getElementById("themeBtn").addEventListener("click", () => {{
    const root = document.documentElement;
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    renderAll();
  }});

  document.querySelectorAll("#presetGroup .preset-btn").forEach((btn) => {{
    btn.addEventListener("click", () => applyPreset(btn.dataset.preset));
  }});

  document.getElementById("applyDateBtn").addEventListener("click", () => {{
    const bars = REPORTS[activeIdx].bars;
    const sIso = document.getElementById("startDateInput").value;
    const eIso = document.getElementById("endDateInput").value;
    if (!sIso || !eIso || sIso > eIso) return;
    let s = bars.findIndex((b) => b.date >= sIso);
    if (s < 0) s = 0;
    let e = bars.length - 1;
    for (let i = bars.length - 1; i >= 0; i--) {{
      if (bars[i].date <= eIso) {{ e = i; break; }}
    }}
    if (e < s) e = s;
    activePreset = "CUSTOM";
    document.querySelectorAll("#presetGroup .preset-btn").forEach((b) => b.classList.remove("active"));
    startIdx = s;
    endIdx = e;
    renderAll();
  }});

  document.getElementById("resetAllBtn").addEventListener("click", () => applyPreset("MAX"));

  document.querySelectorAll("#overlayGroup .toggle-chip").forEach((chip) => {{
    chip.addEventListener("click", () => {{
      const key = chip.dataset.key;
      overlays[key] = !overlays[key];
      chip.classList.toggle("on", overlays[key]);
      drawMainChart();
    }});
  }});

  document.querySelectorAll("#ddModeGroup .seg-btn").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      ddMode = btn.dataset.mode;
      document.querySelectorAll("#ddModeGroup .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
      drawUnderwaterChart();
    }});
  }});

  mainCanvas.addEventListener("mousemove", (e) => {{
    const bars = REPORTS[activeIdx].bars;
    const slice = bars.slice(startIdx, endIdx + 1);
    if (!slice.length) return;
    const rect = mainCanvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const padL = 12;
    const padR = 72;
    const plotW = Math.max(40, rect.width - padL - padR);
    const ratio = Math.max(0, Math.min(1, (x - padL) / plotW));
    hoverIdx = startIdx + Math.round(ratio * (slice.length - 1));
    drawMainChart();
  }});

  mainCanvas.addEventListener("mouseleave", () => {{
    hoverIdx = null;
    drawMainChart();
  }});

  ddCanvas.addEventListener("mousemove", (e) => {{
    const bars = REPORTS[activeIdx].bars;
    const slice = bars.slice(startIdx, endIdx + 1);
    if (!slice.length) return;
    const rect = ddCanvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const padL = 12;
    const padR = 72;
    const plotW = Math.max(40, rect.width - padL - padR);
    const ratio = Math.max(0, Math.min(1, (x - padL) / plotW));
    ddHoverIdx = Math.round(ratio * (slice.length - 1));
    drawUnderwaterChart();
  }});

  ddCanvas.addEventListener("mouseleave", () => {{
    ddHoverIdx = null;
    drawUnderwaterChart();
  }});

  mainCanvas.addEventListener("mousedown", (e) => {{
    if (e.button !== 0) return;
    dragState = {{
      type: "pan",
      startX: e.clientX,
      initStart: startIdx,
      initEnd: endIdx,
    }};
  }});

  mainCanvas.addEventListener("wheel", (e) => {{
    e.preventDefault();
    const bars = REPORTS[activeIdx].bars;
    if (bars.length < 5) return;
    const span = endIdx - startIdx + 1;
    const factor = e.deltaY < 0 ? 0.82 : 1.22;
    const nextSpan = Math.max(10, Math.min(bars.length, Math.round(span * factor)));
    const center = Math.round((startIdx + endIdx) / 2);
    let ns = Math.max(0, center - Math.floor(nextSpan / 2));
    let ne = Math.min(bars.length - 1, ns + nextSpan - 1);
    ns = Math.max(0, ne - nextSpan + 1);
    activePreset = "CUSTOM";
    document.querySelectorAll("#presetGroup .preset-btn").forEach((b) => b.classList.remove("active"));
    startIdx = ns;
    endIdx = ne;
    renderAll();
  }}, {{ passive: false }});

  navCanvas.addEventListener("mousedown", (e) => {{
    const bars = REPORTS[activeIdx].bars;
    if (!bars.length) return;
    const rect = navCanvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const padL = 12;
    const padR = 72;
    const plotW = Math.max(40, rect.width - padL - padR);
    const sx = padL + (startIdx / Math.max(1, bars.length - 1)) * plotW;
    const ex = padL + (endIdx / Math.max(1, bars.length - 1)) * plotW;

    let type = "window";
    if (Math.abs(x - sx) <= 8) type = "left";
    else if (Math.abs(x - ex) <= 8) type = "right";

    dragState = {{
      type,
      startX: e.clientX,
      plotW,
      initStart: startIdx,
      initEnd: endIdx,
    }};
  }});

  navCanvas.addEventListener("dblclick", () => applyPreset("MAX"));

  window.addEventListener("mousemove", (e) => {{
    if (!dragState) return;
    const bars = REPORTS[activeIdx].bars;
    const maxI = bars.length - 1;
    const rect = mainCanvas.getBoundingClientRect();
    const plotW = Math.max(40, rect.width - 84);
    const dx = e.clientX - dragState.startX;
    const deltaIdx = Math.round((dx / plotW) * maxI);

    if (dragState.type === "pan") {{
      const winLen = dragState.initEnd - dragState.initStart;
      let ns = dragState.initStart - deltaIdx;
      let ne = dragState.initEnd - deltaIdx;
      if (ns < 0) {{ ns = 0; ne = winLen; }}
      if (ne > maxI) {{ ne = maxI; ns = Math.max(0, maxI - winLen); }}
      startIdx = ns;
      endIdx = ne;
    }} else if (dragState.type === "left") {{
      startIdx = Math.max(0, Math.min(dragState.initEnd - 5, dragState.initStart + deltaIdx));
    }} else if (dragState.type === "right") {{
      endIdx = Math.min(maxI, Math.max(dragState.initStart + 5, dragState.initEnd + deltaIdx));
    }} else if (dragState.type === "window") {{
      const winLen = dragState.initEnd - dragState.initStart;
      let ns = dragState.initStart + deltaIdx;
      let ne = dragState.initEnd + deltaIdx;
      if (ns < 0) {{ ns = 0; ne = winLen; }}
      if (ne > maxI) {{ ne = maxI; ns = Math.max(0, maxI - winLen); }}
      startIdx = ns;
      endIdx = ne;
    }}

    activePreset = "CUSTOM";
    document.querySelectorAll("#presetGroup .preset-btn").forEach((b) => b.classList.remove("active"));
    renderAll();
  }});

  window.addEventListener("mouseup", () => {{
    dragState = null;
  }});

  window.addEventListener("resize", renderAll);

  buildSymbolSwitcher();
  applyPreset("1Y");
}})();
</script>
</body>
</html>
"""


def write_dashboard(
    reports: list[IndexDrawdownReport],
    output_path: Path,
    is_demo: bool = False,
) -> Path:
    """Write rendered HTML dashboard to output_path and return its resolved Path."""
    resolved = Path(output_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    html = build_dashboard_html(reports, is_demo=is_demo)
    resolved.write_text(html, encoding="utf-8")
    return resolved.resolve()
