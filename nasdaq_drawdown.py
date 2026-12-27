"""Fetch Nasdaq index and ETF data from Yahoo Finance, analyze multi-dimensional drawdowns, and generate an interactive dashboard."""

from __future__ import annotations

import argparse
import calendar
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
import gzip
from http.client import HTTPException
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import math
from pathlib import Path
import statistics
import sys
import threading
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
import webbrowser
import zlib

YAHOO_CHART_RANGE_ENDPOINTS = (
    "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={range_str}&interval={interval}",
    "https://query2.finance.yahoo.com/v8/finance/chart/{symbol}?range={range_str}&interval={interval}",
)

YAHOO_CHART_PERIOD_ENDPOINTS = (
    "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1={period1}&period2={period2}&interval={interval}",
    "https://query2.finance.yahoo.com/v8/finance/chart/{symbol}?period1={period1}&period2={period2}&interval={interval}",
)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Accept-Encoding": "gzip",
    "Connection": "close",
}

SYMBOL_ALIASES = {
    "IXIC": "^IXIC",
    "NASDAQ": "^IXIC",
    "NDX": "^NDX",
    "NASDAQ100": "^NDX",
}

DEFAULT_SYMBOLS = ["^IXIC", "^NDX", "VOO", "DGRO", "SCHD"]

BJT_TZ = timezone(timedelta(hours=8))


class YahooFinanceError(RuntimeError):
    """Raised when Yahoo Finance returns an error or unexpected payload."""


@dataclass(frozen=True)
class OhlcvBar:
    """Single daily OHLCV bar paired with running closing-ATH drawdown."""

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    running_close_ath: float
    drawdown_pct: float


@dataclass(frozen=True)
class PeakComparison:
    """Drawdown metrics relative to a specific peak value."""

    label: str
    peak_price: float
    peak_date: str | None
    points_diff: float
    drawdown_pct: float
    recovery_needed_pct: float


@dataclass(frozen=True)
class MovingAverageMetric:
    """Moving average value and current price deviation."""

    window: int
    value: float
    deviation_pct: float


@dataclass(frozen=True)
class PeriodMetric:
    """Performance and drawdown summary over a lookback period."""

    label: str
    code: str
    return_pct: float
    period_high: float
    period_low: float
    drawdown_from_high_pct: float


@dataclass(frozen=True)
class AnnualMetric:
    """Calendar-year return and intra-year maximum drawdown."""

    year: int
    return_pct: float
    max_drawdown_pct: float
    year_end_close: float


@dataclass(frozen=True)
class IndexDrawdownReport:
    """Comprehensive multi-dimensional drawdown and trend report for an index or ETF."""

    symbol: str
    name: str
    currency: str
    market_time_utc: str
    current_price: float
    previous_close: float | None
    daily_change_points: float | None
    daily_change_pct: float | None
    intraday_ath: PeakComparison
    closing_ath: PeakComparison
    week_52_high: PeakComparison
    week_52_low: float
    week_52_low_date: str | None
    rebound_from_52w_low_pct: float
    week_52_position_pct: float
    regime_label: str
    regime_level: str
    annualized_volatility_1y_pct: float | None
    moving_averages: list[MovingAverageMetric]
    period_metrics: list[PeriodMetric]
    annual_metrics: list[AnnualMetric]
    bars: list[OhlcvBar]
    data_granularity: str = "1d (日线)"
    custom_peak: PeakComparison | None = None


def normalize_symbol(raw_symbol: str) -> str:
    """Normalize common Nasdaq aliases into Yahoo Finance ticker symbols."""
    cleaned = raw_symbol.strip().upper()
    return SYMBOL_ALIASES.get(cleaned, cleaned)


def _load_fed_rates_module() -> Any:
    """Load fed_rates module, falling back to fed.rates.py if not renamed."""
    try:
        import fed_rates

        return fed_rates
    except ModuleNotFoundError:
        alt_path = Path(__file__).resolve().parent / "fed.rates.py"
        if not alt_path.exists():
            raise
        spec = importlib.util.spec_from_file_location("fed_rates", alt_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"无法加载美联储利率模块: {alt_path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules["fed_rates"] = module
        spec.loader.exec_module(module)
        return module


def _decode_http_body(raw_bytes: bytes, content_encoding: str | None) -> str:
    """Decompress gzip/deflate HTTP response bodies if needed and decode UTF-8."""
    encoding = (content_encoding or "").lower()
    if "gzip" in encoding:
        raw_bytes = gzip.decompress(raw_bytes)
    elif "deflate" in encoding:
        raw_bytes = zlib.decompress(raw_bytes)
    return raw_bytes.decode("utf-8")


def fetch_yahoo_chart(
    symbol: str,
    range_str: str = "5y",
    interval: str = "1d",
    period1: int | None = None,
    period2: int | None = None,
    timeout: int = 20,
    max_attempts: int = 3,
) -> dict[str, Any]:
    """Fetch raw chart JSON from Yahoo Finance with gzip, retries, and mirror fallback."""
    encoded_symbol = quote(normalize_symbol(symbol), safe="")
    last_error: Exception | None = None

    templates = (
        YAHOO_CHART_PERIOD_ENDPOINTS
        if period1 is not None and period2 is not None
        else YAHOO_CHART_RANGE_ENDPOINTS
    )

    for attempt in range(max_attempts):
        if attempt > 0:
            time.sleep(0.5 * attempt)
        for template in templates:
            url = template.format(
                symbol=encoded_symbol,
                range_str=range_str,
                period1=period1,
                period2=period2,
                interval=interval,
            )
            request = Request(url, headers=DEFAULT_HEADERS)
            try:
                with urlopen(request, timeout=timeout) as response:
                    raw_bytes = response.read()
                    text = _decode_http_body(
                        raw_bytes, response.headers.get("Content-Encoding")
                    )
                    payload = json.loads(text)
            except (
                HTTPError,
                URLError,
                HTTPException,
                TimeoutError,
                OSError,
                zlib.error,
                json.JSONDecodeError,
            ) as exc:
                last_error = exc
                continue

            chart = payload.get("chart") or {}
            if chart.get("error"):
                raise YahooFinanceError(f"Yahoo Finance API error: {chart['error']}")
            results = chart.get("result") or []
            if not results:
                raise YahooFinanceError(f"No chart data returned for symbol: {symbol}")
            return payload

    raise YahooFinanceError(
        f"Failed to fetch data from Yahoo Finance for {symbol}: {last_error}"
    )


def _extract_raw_series(payload: dict[str, Any]) -> tuple[dict[str, Any], list[Any], dict[str, list[Any]]]:
    """Pull meta, timestamps, and OHLCV lists from a single Yahoo chart response."""
    result = ((payload.get("chart") or {}).get("result") or [{}])[0]
    meta = result.get("meta") or {}
    timestamps = list(result.get("timestamp") or [])
    quote_block = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    series = {
        "open": list(quote_block.get("open") or []),
        "high": list(quote_block.get("high") or []),
        "low": list(quote_block.get("low") or []),
        "close": list(quote_block.get("close") or []),
        "volume": list(quote_block.get("volume") or []),
    }
    return meta, timestamps, series


def _append_raw_series(
    target_ts: list[Any],
    target_series: dict[str, list[Any]],
    src_ts: list[Any],
    src_series: dict[str, list[Any]],
) -> None:
    """Append aligned OHLCV lists from one chunk into the accumulator."""
    n = len(src_ts)
    target_ts.extend(src_ts)
    for key in ("open", "high", "low", "close", "volume"):
        col = src_series.get(key) or []
        if len(col) < n:
            col = col + [None] * (n - len(col))
        target_series[key].extend(col[:n])


def _bisect_daily_span(
    symbol: str,
    start_ts: int,
    end_ts: int,
    timeout: int,
    min_split_seconds: int,
) -> tuple[list[Any], dict[str, list[Any]]]:
    """Split [start_ts, end_ts] at its midpoint and merge both daily halves."""
    mid_ts = (start_ts + end_ts) // 2
    left_ts, left_series = _fetch_daily_span(
        symbol, start_ts, mid_ts, timeout=timeout, min_split_seconds=min_split_seconds
    )
    right_ts, right_series = _fetch_daily_span(
        symbol, mid_ts, end_ts, timeout=timeout, min_split_seconds=min_split_seconds
    )
    merged_ts: list[Any] = []
    merged_series: dict[str, list[Any]] = {
        k: [] for k in ("open", "high", "low", "close", "volume")
    }
    _append_raw_series(merged_ts, merged_series, left_ts, left_series)
    _append_raw_series(merged_ts, merged_series, right_ts, right_series)
    return merged_ts, merged_series


def _fetch_daily_span(
    symbol: str,
    start_ts: int,
    end_ts: int,
    timeout: int = 20,
    min_split_seconds: int = 180 * 86400,
) -> tuple[list[Any], dict[str, list[Any]]]:
    """Fetch a [start_ts, end_ts] daily span, bisecting on downsampling or transient cuts."""
    empty: dict[str, list[Any]] = {k: [] for k in ("open", "high", "low", "close", "volume")}
    if end_ts <= start_ts:
        return [], empty

    try:
        payload = fetch_yahoo_chart(
            symbol=symbol,
            interval="1d",
            period1=start_ts,
            period2=end_ts,
            timeout=timeout,
        )
    except YahooFinanceError as exc:
        if "No chart data returned" in str(exc):
            return [], empty
        if (end_ts - start_ts) > min_split_seconds:
            return _bisect_daily_span(symbol, start_ts, end_ts, timeout, min_split_seconds)
        raise

    meta, ts_list, series = _extract_raw_series(payload)
    granularity = str(meta.get("dataGranularity") or "1d").lower()
    if granularity != "1d" and len(ts_list) > 1 and (end_ts - start_ts) > min_split_seconds:
        return _bisect_daily_span(symbol, start_ts, end_ts, timeout, min_split_seconds)

    return ts_list, series


def fetch_daily_history(
    symbol: str,
    years: int | None = None,
    chunk_years: int = 5,
    timeout: int = 20,
) -> dict[str, Any]:
    """Fetch true daily (1d) full history by chunking period1/period2 requests."""
    if years is not None and years <= 0:
        raise ValueError(f"years must be positive, got {years}")

    initial_range = f"{years}y" if years is not None and years <= 5 else "5y"
    recent_payload = fetch_yahoo_chart(
        symbol=symbol, range_str=initial_range, interval="1d", timeout=timeout
    )
    meta, recent_ts, recent_series = _extract_raw_series(recent_payload)

    now_ts = int(meta.get("regularMarketTime") or datetime.now(tz=timezone.utc).timestamp())
    valid_recent_ts = [int(t) for t in recent_ts if t is not None]
    earliest_ts = min(valid_recent_ts) if valid_recent_ts else now_ts

    if str(meta.get("dataGranularity") or "1d").lower() != "1d" and valid_recent_ts:
        span_start = now_ts - (years if years is not None else 5) * 365 * 86400
        recent_ts, recent_series = _fetch_daily_span(
            symbol, span_start, now_ts + 86400, timeout=timeout
        )
        valid_recent_ts = [int(t) for t in recent_ts if t is not None]
        earliest_ts = min(valid_recent_ts) if valid_recent_ts else now_ts

    if years is not None:
        target_start_ts = now_ts - years * 365 * 86400
    else:
        first_trade = meta.get("firstTradeDate")
        if first_trade is not None and int(first_trade) > 0:
            target_start_ts = int(first_trade)
        else:
            target_start_ts = int(datetime(1971, 1, 1, tzinfo=timezone.utc).timestamp())

    combined_ts: list[Any] = []
    combined_series: dict[str, list[Any]] = {
        k: [] for k in ("open", "high", "low", "close", "volume")
    }

    if target_start_ts < earliest_ts - 86400:
        chunk_seconds = chunk_years * 365 * 86400
        windows: list[tuple[int, int]] = []
        cursor_end = earliest_ts
        while cursor_end > target_start_ts:
            cursor_start = max(target_start_ts, cursor_end - chunk_seconds)
            windows.append((cursor_start, cursor_end))
            cursor_end = cursor_start
        for chunk_start, chunk_end in reversed(windows):
            c_ts, c_series = _fetch_daily_span(
                symbol, chunk_start, chunk_end, timeout=timeout
            )
            _append_raw_series(combined_ts, combined_series, c_ts, c_series)

    _append_raw_series(combined_ts, combined_series, recent_ts, recent_series)

    merged_meta = dict(meta)
    merged_meta["dataGranularity"] = "1d"
    return {
        "chart": {
            "result": [
                {
                    "meta": merged_meta,
                    "timestamp": combined_ts,
                    "indicators": {"quote": [combined_series]},
                }
            ],
            "error": None,
        }
    }


def _merge_chart_payloads(
    base_payload: dict[str, Any],
    inc_payload: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """Merge base chart payload with incremental payload; return (merged_payload, new_bar_count)."""
    b_meta, b_ts, b_series = _extract_raw_series(base_payload)
    i_meta, i_ts, i_series = _extract_raw_series(inc_payload)

    existing_dates: set[str] = set()
    merged_by_ts: dict[int, dict[str, Any]] = {}

    for idx, raw_t in enumerate(b_ts):
        if raw_t is None:
            continue
        t_int = int(raw_t)
        d_str = _format_utc_date(t_int)
        if d_str:
            existing_dates.add(d_str)
        merged_by_ts[t_int] = {
            key: (b_series.get(key) or [])[idx] if idx < len(b_series.get(key) or []) else None
            for key in ("open", "high", "low", "close", "volume")
        }

    new_bars = 0
    for idx, raw_t in enumerate(i_ts):
        if raw_t is None:
            continue
        t_int = int(raw_t)
        d_str = _format_utc_date(t_int)
        if d_str and d_str not in existing_dates:
            existing_dates.add(d_str)
            new_bars += 1
        merged_by_ts[t_int] = {
            key: (i_series.get(key) or [])[idx] if idx < len(i_series.get(key) or []) else None
            for key in ("open", "high", "low", "close", "volume")
        }

    sorted_ts = sorted(merged_by_ts)
    merged_series: dict[str, list[Any]] = {
        key: [merged_by_ts[t][key] for t in sorted_ts]
        for key in ("open", "high", "low", "close", "volume")
    }

    merged_meta = dict(b_meta)
    merged_meta.update(i_meta)
    merged_meta["dataGranularity"] = "1d"
    merged_payload = {
        "chart": {
            "result": [
                {
                    "meta": merged_meta,
                    "timestamp": sorted_ts,
                    "indicators": {"quote": [merged_series]},
                }
            ],
            "error": None,
        }
    }
    return merged_payload, new_bars


def _cloud_store_path(cloud_store_dir: Path, symbol: str) -> Path:
    """Resolve cloud store JSON path for a given index symbol."""
    norm = normalize_symbol(symbol)
    safe_name = norm.replace("^", "").replace("/", "_")
    return cloud_store_dir / f"{safe_name}_cloud_daily.json"


def _load_json_payload(path: Path) -> dict[str, Any] | None:
    """Safely load a chart JSON payload from disk/cloud mount."""
    if not path.exists():
        return None
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if ((loaded.get("chart") or {}).get("result") or []):
            return loaded
    except (OSError, json.JSONDecodeError):
        return None
    return None


def _save_json_payload(path: Path, payload: dict[str, Any]) -> None:
    """Persist chart JSON payload to target path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def fetch_daily_history_incremental(
    symbol: str,
    years: int | None = None,
    cache_dir: Path | None = None,
    cloud_store_dir: Path | None = None,
    timeout: int = 20,
) -> tuple[dict[str, Any], str]:
    """Load cloud/local history, fetch incremental daily data if available, and save to cloud."""
    store_path = (
        _cloud_store_path(cloud_store_dir, symbol)
        if cloud_store_dir is not None
        else None
    )
    local_cache_path = (
        _cloud_store_path(cache_dir, symbol)
        if cache_dir is not None
        else None
    )

    base_payload: dict[str, Any] | None = None
    source_label = "全量新拉取"
    if store_path is not None:
        base_payload = _load_json_payload(store_path)
        if base_payload is not None:
            source_label = f"云端基线 ({store_path})"
    if base_payload is None and local_cache_path is not None:
        base_payload = _load_json_payload(local_cache_path)
        if base_payload is not None:
            source_label = f"本地缓存 ({local_cache_path})"

    if base_payload is not None:
        _, b_ts, _ = _extract_raw_series(base_payload)
        valid_ts = [int(t) for t in b_ts if t is not None]
        if valid_ts:
            last_ts = max(valid_ts)
            now_ts = int(datetime.now(tz=timezone.utc).timestamp())
            inc_start = max(0, last_ts - 14 * 86400)
            inc_ts, inc_series = _fetch_daily_span(
                symbol=symbol,
                start_ts=inc_start,
                end_ts=now_ts + 86400,
                timeout=timeout,
            )
            latest_meta_payload = fetch_yahoo_chart(
                symbol=symbol, range_str="5d", interval="1d", timeout=timeout
            )
            l_meta, _, _ = _extract_raw_series(latest_meta_payload)
            inc_payload = {
                "chart": {
                    "result": [
                        {
                            "meta": l_meta,
                            "timestamp": inc_ts,
                            "indicators": {"quote": [inc_series]},
                        }
                    ],
                    "error": None,
                }
            }
            merged_payload, new_bars = _merge_chart_payloads(base_payload, inc_payload)
            if store_path is not None:
                try:
                    _save_json_payload(store_path, merged_payload)
                except OSError:
                    pass
            if local_cache_path is not None:
                try:
                    _save_json_payload(local_cache_path, merged_payload)
                except OSError:
                    pass
            if new_bars > 0:
                return merged_payload, f"{source_label} -> 新增 {new_bars} 个日线交易日并已保存云端"
            return merged_payload, f"{source_label} -> 无新增交易日，已同步最新收盘行情"

    full_payload = fetch_daily_history(symbol=symbol, years=years, timeout=timeout)
    if store_path is not None:
        try:
            _save_json_payload(store_path, full_payload)
        except OSError:
            pass
    if local_cache_path is not None:
        try:
            _save_json_payload(local_cache_path, full_payload)
        except OSError:
            pass
    return full_payload, f"{source_label} -> 已完成首次全量拉取并保存"


def _format_utc_date(timestamp: int | float | None) -> str | None:
    """Convert a Unix timestamp into an ISO date string (YYYY-MM-DD)."""
    if timestamp is None:
        return None
    return datetime.fromtimestamp(float(timestamp), tz=timezone.utc).strftime("%Y-%m-%d")


def _format_utc_datetime(timestamp: int | float | None) -> str:
    """Convert a Unix timestamp into a UTC datetime string."""
    if timestamp is None:
        return "N/A"
    return datetime.fromtimestamp(float(timestamp), tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )


def _subtract_months(ref_date: date, months: int) -> date:
    """Subtract calendar months from a date, clamping day to month length."""
    total_months = ref_date.year * 12 + (ref_date.month - 1) - months
    year, month_zero = divmod(total_months, 12)
    month = month_zero + 1
    day = min(ref_date.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _build_peak_comparison(
    label: str,
    current_price: float,
    peak_price: float,
    peak_date: str | None = None,
) -> PeakComparison:
    """Calculate points difference, drawdown percentage, and recovery gain needed."""
    if peak_price <= 0:
        raise ValueError(f"Peak price must be positive, got {peak_price}")
    if current_price <= 0:
        raise ValueError(f"Current price must be positive, got {current_price}")

    points_diff = current_price - peak_price
    drawdown_pct = (points_diff / peak_price) * 100.0
    recovery_needed_pct = ((peak_price / current_price) - 1.0) * 100.0
    return PeakComparison(
        label=label,
        peak_price=round(peak_price, 2),
        peak_date=peak_date,
        points_diff=round(points_diff, 2),
        drawdown_pct=round(drawdown_pct, 2),
        recovery_needed_pct=round(max(0.0, recovery_needed_pct), 2),
    )


def _extract_ohlcv_bars(
    timestamps: list[int | float | None],
    quote_block: dict[str, Any],
) -> list[OhlcvBar]:
    """Build chronologically sorted, deduplicated OHLCV bars with running drawdown."""
    opens = quote_block.get("open") or []
    highs = quote_block.get("high") or []
    lows = quote_block.get("low") or []
    closes = quote_block.get("close") or []
    volumes = quote_block.get("volume") or []

    deduped: dict[str, tuple[int, float, float, float, float, int]] = {}
    for idx, ts in enumerate(timestamps):
        if ts is None:
            continue
        raw_close = closes[idx] if idx < len(closes) else None
        if raw_close is None or float(raw_close) <= 0:
            continue
        close_val = float(raw_close)

        raw_open = opens[idx] if idx < len(opens) else None
        raw_high = highs[idx] if idx < len(highs) else None
        raw_low = lows[idx] if idx < len(lows) else None
        raw_vol = volumes[idx] if idx < len(volumes) else None

        open_val = float(raw_open) if raw_open is not None and float(raw_open) > 0 else close_val
        high_val = float(raw_high) if raw_high is not None and float(raw_high) > 0 else close_val
        low_val = float(raw_low) if raw_low is not None and float(raw_low) > 0 else close_val
        high_val = max(high_val, open_val, close_val)
        low_val = min(low_val, open_val, close_val)
        vol_val = int(raw_vol) if raw_vol is not None and float(raw_vol) >= 0 else 0

        date_str = _format_utc_date(ts)
        if date_str is None:
            continue
        deduped[date_str] = (int(ts), open_val, high_val, low_val, close_val, vol_val)

    bars: list[OhlcvBar] = []
    running_ath = 0.0
    for date_str in sorted(deduped):
        _, open_val, high_val, low_val, close_val, vol_val = deduped[date_str]
        running_ath = max(running_ath, close_val)
        dd_pct = ((close_val / running_ath) - 1.0) * 100.0 if running_ath > 0 else 0.0
        bars.append(
            OhlcvBar(
                date=date_str,
                open=round(open_val, 2),
                high=round(high_val, 2),
                low=round(low_val, 2),
                close=round(close_val, 2),
                volume=vol_val,
                running_close_ath=round(running_ath, 2),
                drawdown_pct=round(dd_pct, 2),
            )
        )
    return bars


def _resolve_previous_close(
    meta: dict[str, Any],
    bars: list[OhlcvBar],
    market_date: str | None,
) -> float | None:
    """Determine previous trading day's close without falling for chartPreviousClose."""
    meta_prev = meta.get("regularMarketPreviousClose")
    if meta_prev is not None and float(meta_prev) > 0:
        return float(meta_prev)

    if len(bars) >= 2:
        if market_date is None or bars[-1].date == market_date:
            return bars[-2].close
        return bars[-1].close
    return None


def _classify_regime(drawdown_pct: float) -> tuple[str, str]:
    """Classify drawdown depth into intuitive market regime label and severity level."""
    if drawdown_pct >= -0.5:
        return ("处于历史高位区间", "peak")
    if drawdown_pct > -5.0:
        return ("正常震荡 (<5%)", "normal")
    if drawdown_pct > -10.0:
        return ("温和回调 (5% ~ 10%)", "pullback")
    if drawdown_pct > -20.0:
        return ("技术性调整 (10% ~ 20%)", "correction")
    return ("熊市回撤区间 (≥20%)", "bear")


def _compute_moving_averages(
    bars: list[OhlcvBar],
    current_price: float,
    windows: tuple[int, ...] = (20, 50, 200),
) -> list[MovingAverageMetric]:
    """Compute simple moving averages and current price deviation percentages."""
    metrics: list[MovingAverageMetric] = []
    closes = [bar.close for bar in bars]
    for window in windows:
        if len(closes) < window:
            continue
        ma_val = sum(closes[-window:]) / window
        dev_pct = ((current_price / ma_val) - 1.0) * 100.0 if ma_val > 0 else 0.0
        metrics.append(
            MovingAverageMetric(
                window=window,
                value=round(ma_val, 2),
                deviation_pct=round(dev_pct, 2),
            )
        )
    return metrics


def _compute_annualized_volatility(bars: list[OhlcvBar], trading_days: int = 252) -> float | None:
    """Compute 1-year annualized daily return volatility (%)."""
    window_bars = bars[-(trading_days + 1) :]
    if len(window_bars) < 21:
        return None
    returns = [
        (window_bars[i].close / window_bars[i - 1].close) - 1.0
        for i in range(1, len(window_bars))
        if window_bars[i - 1].close > 0
    ]
    if len(returns) < 20:
        return None
    vol = statistics.stdev(returns) * math.sqrt(trading_days) * 100.0
    return round(vol, 2)


def _compute_period_metrics(
    bars: list[OhlcvBar],
    current_price: float,
) -> list[PeriodMetric]:
    """Calculate returns and period-high drawdowns across standard timeframes."""
    if not bars:
        return []

    latest_date = date.fromisoformat(bars[-1].date)
    metrics: list[PeriodMetric] = []

    if len(bars) >= 6:
        base_close = bars[-6].close
        window = bars[-5:]
        p_high = max(max(b.high for b in window), current_price)
        p_low = min(min(b.low for b in window), current_price)
        metrics.append(
            PeriodMetric(
                label="近5个交易日",
                code="5D",
                return_pct=round(((current_price / base_close) - 1.0) * 100.0, 2),
                period_high=round(p_high, 2),
                period_low=round(p_low, 2),
                drawdown_from_high_pct=round(((current_price / p_high) - 1.0) * 100.0, 2),
            )
        )

    specs: list[tuple[str, str, date]] = [
        ("近1个月", "1M", _subtract_months(latest_date, 1)),
        ("近3个月", "3M", _subtract_months(latest_date, 3)),
        ("近6个月", "6M", _subtract_months(latest_date, 6)),
        ("年初至今", "YTD", date(latest_date.year, 1, 1)),
        ("近1年", "1Y", _subtract_months(latest_date, 12)),
        ("近3年", "3Y", _subtract_months(latest_date, 36)),
        ("近5年", "5Y", _subtract_months(latest_date, 60)),
    ]

    for label, code, start_dt in specs:
        start_iso = start_dt.isoformat()
        if code == "YTD":
            prev_year_bars = [b for b in bars if b.date < start_iso]
            in_period = [b for b in bars if b.date >= start_iso]
            if not in_period:
                continue
            base_close = prev_year_bars[-1].close if prev_year_bars else in_period[0].open
        else:
            before_or_on = [b for b in bars if b.date <= start_iso]
            if not before_or_on:
                continue
            base_close = before_or_on[-1].close
            in_period = [b for b in bars if b.date >= start_iso]
            if not in_period:
                in_period = [bars[-1]]

        if base_close <= 0:
            continue
        p_high = max(max(b.high for b in in_period), current_price)
        p_low = min(min(b.low for b in in_period), current_price)
        metrics.append(
            PeriodMetric(
                label=label,
                code=code,
                return_pct=round(((current_price / base_close) - 1.0) * 100.0, 2),
                period_high=round(p_high, 2),
                period_low=round(p_low, 2),
                drawdown_from_high_pct=round(((current_price / p_high) - 1.0) * 100.0, 2),
            )
        )
    return metrics


def _detect_data_granularity(bars: list[OhlcvBar], meta: dict[str, Any]) -> str:
    """Detect actual bar cadence from consecutive bar spacing (fallback to meta)."""
    if len(bars) >= 5:
        dates = [date.fromisoformat(b.date) for b in bars[-260:]]
        gaps = [
            (dates[i] - dates[i - 1]).days
            for i in range(1, len(dates))
            if (dates[i] - dates[i - 1]).days > 0
        ]
        if gaps:
            median_gap = statistics.median(gaps)
            if median_gap <= 3:
                return "1d (日线)"
            if median_gap <= 9:
                return "1wk (周线)"
            return "1mo (月线)"
    raw = str(meta.get("dataGranularity") or "1d").lower()
    if raw == "1d":
        return "1d (日线)"
    if raw == "1wk":
        return "1wk (周线)"
    if raw == "1mo":
        return "1mo (月线)"
    return raw


def _compute_annual_metrics(bars: list[OhlcvBar], max_years: int = 10) -> list[AnnualMetric]:
    """Calculate annual returns and intra-year maximum drawdowns for recent years."""
    if not bars:
        return []

    by_year: dict[int, list[OhlcvBar]] = {}
    for bar in bars:
        year = int(bar.date[:4])
        by_year.setdefault(year, []).append(bar)

    years = sorted(by_year)
    annual_metrics: list[AnnualMetric] = []
    for idx, year in enumerate(years):
        year_bars = by_year[year]
        prev_close = by_year[years[idx - 1]][-1].close if idx > 0 else year_bars[0].open
        if prev_close <= 0:
            continue
        end_close = year_bars[-1].close
        year_return = ((end_close / prev_close) - 1.0) * 100.0

        running_peak = prev_close
        max_dd = 0.0
        for bar in year_bars:
            running_peak = max(running_peak, bar.close)
            dd = ((bar.close / running_peak) - 1.0) * 100.0
            max_dd = min(max_dd, dd)

        annual_metrics.append(
            AnnualMetric(
                year=year,
                return_pct=round(year_return, 2),
                max_drawdown_pct=round(max_dd, 2),
                year_end_close=round(end_close, 2),
            )
        )
    return annual_metrics[-max_years:]


def analyze_drawdown(
    chart_payload: dict[str, Any],
    custom_peak: float | None = None,
) -> IndexDrawdownReport:
    """Compute comprehensive drawdown and trend metrics from a Yahoo chart payload."""
    results = (chart_payload.get("chart") or {}).get("result") or []
    if not results:
        raise YahooFinanceError("Chart payload contains no result entries.")

    result = results[0]
    meta = result.get("meta") or {}
    timestamps = result.get("timestamp") or []
    quote_block = ((result.get("indicators") or {}).get("quote") or [{}])[0]

    bars = _extract_ohlcv_bars(timestamps, quote_block)

    raw_current = meta.get("regularMarketPrice")
    if raw_current is None:
        if not bars:
            raise YahooFinanceError("Unable to determine current index price.")
        current_price = bars[-1].close
    else:
        current_price = float(raw_current)

    market_ts = meta.get("regularMarketTime")
    market_date = _format_utc_date(market_ts) or (bars[-1].date if bars else None)

    intraday_candidates: list[tuple[float, str | None]] = [
        (bar.high, bar.date) for bar in bars
    ]
    day_high = meta.get("regularMarketDayHigh")
    if day_high is not None and float(day_high) > 0:
        intraday_candidates.append((float(day_high), market_date))
    intraday_candidates.append((current_price, market_date))
    intraday_ath_price, intraday_ath_date = max(
        intraday_candidates, key=lambda item: item[0]
    )

    closing_candidates: list[tuple[float, str | None]] = [
        (bar.close, bar.date) for bar in bars
    ]
    closing_candidates.append((current_price, market_date))
    closing_ath_price, closing_ath_date = max(
        closing_candidates, key=lambda item: item[0]
    )

    cutoff_iso = (
        (date.fromisoformat(market_date).toordinal() - 365)
        if market_date is not None
        else None
    )
    recent_52w_bars = (
        [b for b in bars if date.fromisoformat(b.date).toordinal() >= cutoff_iso]
        if cutoff_iso is not None
        else bars[-252:]
    )

    week_52_high_candidates: list[tuple[float, str | None]] = [
        (b.high, b.date) for b in recent_52w_bars
    ]
    meta_52w_high = meta.get("fiftyTwoWeekHigh")
    if meta_52w_high is not None and float(meta_52w_high) > 0:
        week_52_high_candidates.append((float(meta_52w_high), None))
    week_52_high_candidates.append((current_price, market_date))
    week_52_high_price, week_52_high_date = max(
        week_52_high_candidates, key=lambda item: item[0]
    )

    week_52_low_candidates: list[tuple[float, str | None]] = [
        (b.low, b.date) for b in recent_52w_bars
    ]
    meta_52w_low = meta.get("fiftyTwoWeekLow")
    if meta_52w_low is not None and float(meta_52w_low) > 0:
        week_52_low_candidates.append((float(meta_52w_low), None))
    week_52_low_candidates.append((current_price, market_date))
    week_52_low_price, week_52_low_date = min(
        week_52_low_candidates, key=lambda item: item[0]
    )

    rebound_from_52w_low = (
        ((current_price / week_52_low_price) - 1.0) * 100.0
        if week_52_low_price > 0
        else 0.0
    )
    if week_52_high_price > week_52_low_price:
        pos_pct = (
            (current_price - week_52_low_price)
            / (week_52_high_price - week_52_low_price)
        ) * 100.0
        week_52_position_pct = max(0.0, min(100.0, pos_pct))
    else:
        week_52_position_pct = 100.0

    previous_close = _resolve_previous_close(meta, bars, market_date)
    daily_change_points: float | None = None
    daily_change_pct: float | None = None
    if previous_close is not None and previous_close > 0:
        daily_change_points = round(current_price - previous_close, 2)
        daily_change_pct = round((daily_change_points / previous_close) * 100.0, 2)

    intraday_ath = _build_peak_comparison(
        "历史最高点(盘中)", current_price, intraday_ath_price, intraday_ath_date
    )
    closing_ath = _build_peak_comparison(
        "历史最高点(收盘)", current_price, closing_ath_price, closing_ath_date
    )
    week_52_high = _build_peak_comparison(
        "52周最高点", current_price, week_52_high_price, week_52_high_date
    )
    custom_comparison = (
        _build_peak_comparison("自定义参考高点", current_price, custom_peak)
        if custom_peak is not None
        else None
    )

    regime_label, regime_level = _classify_regime(intraday_ath.drawdown_pct)

    return IndexDrawdownReport(
        symbol=str(meta.get("symbol") or "N/A"),
        name=str(meta.get("longName") or meta.get("shortName") or meta.get("symbol") or "Nasdaq"),
        currency=str(meta.get("currency") or "USD"),
        market_time_utc=_format_utc_datetime(market_ts),
        current_price=round(current_price, 2),
        previous_close=round(previous_close, 2) if previous_close is not None else None,
        daily_change_points=daily_change_points,
        daily_change_pct=daily_change_pct,
        intraday_ath=intraday_ath,
        closing_ath=closing_ath,
        week_52_high=week_52_high,
        week_52_low=round(week_52_low_price, 2),
        week_52_low_date=week_52_low_date,
        rebound_from_52w_low_pct=round(rebound_from_52w_low, 2),
        week_52_position_pct=round(week_52_position_pct, 1),
        regime_label=regime_label,
        regime_level=regime_level,
        annualized_volatility_1y_pct=_compute_annualized_volatility(bars),
        moving_averages=_compute_moving_averages(bars, current_price),
        period_metrics=_compute_period_metrics(bars, current_price),
        annual_metrics=_compute_annual_metrics(bars),
        bars=bars,
        data_granularity=_detect_data_granularity(bars, meta),
        custom_peak=custom_comparison,
    )


def get_nasdaq_drawdown(
    symbol: str = "^IXIC",
    custom_peak: float | None = None,
    years: int | None = None,
    timeout: int = 15,
    cache_dir: Path | None = None,
    cloud_store_dir: Path | None = None,
) -> IndexDrawdownReport:
    """Fetch true daily Yahoo Finance history with incremental cloud/local persistence."""
    payload, status_msg = fetch_daily_history_incremental(
        symbol=symbol,
        years=years,
        cache_dir=cache_dir,
        cloud_store_dir=cloud_store_dir,
        timeout=timeout,
    )
    print(f"[数据同步] {symbol}: {status_msg}", file=sys.stderr)
    return analyze_drawdown(payload, custom_peak=custom_peak)


def build_demo_payload(symbol: str = "^IXIC") -> dict[str, Any]:
    """Generate a synthetic multi-year Yahoo-compatible payload for offline dashboard preview."""
    norm = normalize_symbol(symbol)
    preset_map = {
        "^IXIC": (11200.0, "NASDAQ Composite", 0.00055, 0.0090, 4_200_000_000),
        "^NDX": (12800.0, "NASDAQ-100", 0.00062, 0.0100, 1_500_000_000),
        "VOO": (300.0, "Vanguard S&P 500 ETF", 0.00048, 0.0070, 5_500_000),
        "DGRO": (42.0, "iShares Core Dividend Growth ETF", 0.00038, 0.0055, 2_200_000),
        "SCHD": (58.0, "Schwab US Dividend Equity ETF", 0.00034, 0.0050, 3_600_000),
    }
    base_price, name, base_trend, base_wave, base_vol = preset_map.get(
        norm, (100.0, norm, 0.00040, 0.0070, 1_000_000)
    )

    start_ord = date(2020, 1, 2).toordinal()
    end_ord = date(2026, 12, 11).toordinal()
    timestamps: list[int] = []
    opens: list[float] = []
    highs: list[float] = []
    lows: list[float] = []
    closes: list[float] = []
    volumes: list[int] = []

    price = base_price
    for idx, ordinal in enumerate(range(start_ord, end_ord + 1)):
        dt = date.fromordinal(ordinal)
        if dt.weekday() >= 5:
            continue
        ts = int(datetime(dt.year, dt.month, dt.day, 21, 0, tzinfo=timezone.utc).timestamp())
        trend = base_trend
        wave = base_wave * math.sin(idx / 42.0) + (base_wave * 0.55) * math.cos(idx / 17.0)
        if dt.year == 2022:
            trend = -0.0009 if norm in ("^IXIC", "^NDX") else -0.00045
        elif dt.year == 2026 and dt.month >= 10:
            trend = -0.0018 if norm in ("^IXIC", "^NDX") else -0.0008
        prev = price
        price = max(1.0, price * (1.0 + trend + wave))
        day_high = max(prev, price) * (1.0 + abs(0.004 * math.sin(idx)))
        day_low = min(prev, price) * (1.0 - abs(0.004 * math.cos(idx)))

        timestamps.append(ts)
        opens.append(round(prev, 2))
        highs.append(round(day_high, 2))
        lows.append(round(day_low, 2))
        closes.append(round(price, 2))
        volumes.append(int(base_vol + base_vol * 0.2 * abs(math.sin(idx / 7.0))))

    return {
        "chart": {
            "result": [
                {
                    "meta": {
                        "symbol": norm,
                        "longName": f"{name} (Demo Sample)",
                        "currency": "USD",
                        "regularMarketPrice": closes[-1],
                        "regularMarketPreviousClose": closes[-2],
                        "regularMarketDayHigh": highs[-1],
                        "regularMarketTime": timestamps[-1],
                    },
                    "timestamp": timestamps,
                    "indicators": {
                        "quote": [
                            {
                                "open": opens,
                                "high": highs,
                                "low": lows,
                                "close": closes,
                                "volume": volumes,
                            }
                        ]
                    },
                }
            ],
            "error": None,
        }
    }


def _format_peak_line(peak: PeakComparison) -> str:
    date_part = f" ({peak.peak_date})" if peak.peak_date else ""
    return (
        f"- {peak.label}: {peak.peak_price:,.2f}{date_part} | "
        f"当前跌幅: {peak.drawdown_pct:+.2f}% ({peak.points_diff:+,.2f} 点) | "
        f"回本需涨: +{peak.recovery_needed_pct:.2f}%"
    )


def format_report(report: IndexDrawdownReport) -> str:
    """Format an IndexDrawdownReport as a readable Chinese summary."""
    lines = [
        f"标的: {report.name} ({report.symbol})",
        f"时间: {report.market_time_utc} | 数据粒度: {report.data_granularity} ({len(report.bars)} 个交易日)",
        f"当前点位: {report.current_price:,.2f} {report.currency} | 状态: {report.regime_label}",
    ]
    if report.daily_change_points is not None and report.daily_change_pct is not None:
        lines.append(
            f"较前收涨跌: {report.daily_change_pct:+.2f}% ({report.daily_change_points:+,.2f} 点, "
            f"前收 {report.previous_close:,.2f})"
        )
    lines.extend(
        [
            "",
            "距离各阶段高点跌幅 (负值表示回撤幅度):",
            _format_peak_line(report.intraday_ath),
            _format_peak_line(report.closing_ath),
            _format_peak_line(report.week_52_high),
            f"- 52周区间位置: {report.week_52_position_pct:.1f}% "
            f"(52周低点 {report.week_52_low:,.2f}, 反弹 +{report.rebound_from_52w_low_pct:.2f}%)",
        ]
    )
    if report.moving_averages:
        ma_summary = " | ".join(
            f"MA{ma.window}: {ma.value:,.2f} ({ma.deviation_pct:+.2f}%)"
            for ma in report.moving_averages
        )
        lines.append(f"- 均线位置: {ma_summary}")
    if report.custom_peak is not None:
        lines.append(_format_peak_line(report.custom_peak))
    return "\n".join(lines)


def _report_to_json_dict(report: IndexDrawdownReport, include_bars: bool = False) -> dict[str, Any]:
    """Serialize report to a JSON-friendly dict (omitting full daily bars unless requested)."""
    data = asdict(report)
    if not include_bars:
        data["bars_count"] = len(report.bars)
        data.pop("bars", None)
    return data


def _inject_time_sync_script(html_path: Path, sync_interval_sec: int = 60) -> None:
    """Inject BJT clock & countdown bar without forcing page reloads that reset user ranges."""
    if not html_path.exists():
        return
    content = html_path.read_text(encoding="utf-8")
    marker = "/* NASDAQ_TIME_SYNC_AUTO_REFRESH */"
    if marker in content:
        return

    sync_snippet = f"""
<script>
{marker}
(function() {{
  const bar = document.createElement('div');
  bar.id = 'bjt-time-sync-bar';
  bar.style.cssText = 'position:fixed;right:14px;bottom:14px;z-index:9999;background:rgba(15,23,42,0.86);color:#e2e8f0;padding:6px 12px;border-radius:8px;font-size:12px;font-family:monospace;backdrop-filter:blur(6px);border:1px solid rgba(148,163,184,0.25);';
  document.addEventListener('DOMContentLoaded', () => document.body.appendChild(bar));
  if (document.body) document.body.appendChild(bar);

  function updateClockAndSchedule() {{
    const now = new Date();
    const bjtFormatter = new Intl.DateTimeFormat('zh-CN', {{
      timeZone: 'Asia/Shanghai',
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit',
      hour12: false
    }});
    const bjtStr = bjtFormatter.format(now);
    const next11 = new Date(now);
    next11.setHours(11, 0, 0, 0);
    if (now >= next11) next11.setDate(next11.getDate() + 1);
    const remSec = Math.max(0, Math.floor((next11 - now) / 1000));
    const hh = String(Math.floor(remSec / 3600)).padStart(2, '0');
    const mm = String(Math.floor((remSec % 3600) / 60)).padStart(2, '0');
    const ss = String(remSec % 60).padStart(2, '0');
    bar.textContent = `BJT ${{bjtStr}} | 距11:00更新 ${{hh}}:${{mm}}:${{ss}}`;
  }}

  updateClockAndSchedule();
  setInterval(updateClockAndSchedule, 1000);
}})();
</script>
"""
    if "</body>" in content:
        updated = content.replace("</body>", f"{sync_snippet}\n</body>", 1)
    else:
        updated = content + sync_snippet
    html_path.write_text(updated, encoding="utf-8")


def _start_local_dashboard_server(serve_dir: Path, port: int) -> ThreadingHTTPServer:
    """Start a background HTTP server serving generated dashboard files without caching."""

    class NoCacheHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(serve_dir), **kwargs)

        def end_headers(self) -> None:
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            super().end_headers()

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", port), NoCacheHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _seconds_until_next_bjt_11() -> float:
    """Compute sleep seconds until the next 11:00:00 Beijing Time (UTC+8)."""
    now_bjt = datetime.now(tz=BJT_TZ)
    target_bjt = now_bjt.replace(hour=11, minute=0, second=0, microsecond=0)
    if now_bjt >= target_bjt:
        target_bjt = target_bjt + timedelta(days=1)
    return max(1.0, (target_bjt - now_bjt).total_seconds())


def _run_once(args: argparse.Namespace) -> int:
    """Execute one fetch-analyze-render cycle based on parsed CLI arguments."""
    cache_dir = Path(args.cache_dir) if args.cache_dir else None
    cloud_store_dir = Path(args.cloud_store) if args.cloud_store else None
    reports: list[IndexDrawdownReport] = []
    try:
        for raw_sym in args.symbol:
            if args.demo:
                payload = build_demo_payload(raw_sym)
                reports.append(analyze_drawdown(payload, custom_peak=args.peak))
            else:
                reports.append(
                    get_nasdaq_drawdown(
                        symbol=raw_sym,
                        custom_peak=args.peak,
                        years=args.years,
                        cache_dir=cache_dir,
                        cloud_store_dir=cloud_store_dir,
                    )
                )
    except (YahooFinanceError, ValueError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1

    fed_rates = None
    if not getattr(args, "no_fed", False):
        fed_cache_path = (
            (cloud_store_dir or cache_dir or Path("cloud_data")) / "fed_rates_cache.json"
        )
        try:
            fed_mod = _load_fed_rates_module()
            build_demo_fed_rate_history = fed_mod.build_demo_fed_rate_history
            fetch_fed_rate_history_with_cache = getattr(
                fed_mod, "fetch_fed_rate_history_with_cache", None
            )

            if args.demo:
                fed_rates = build_demo_fed_rate_history()
            elif callable(fetch_fed_rate_history_with_cache):
                earliest_bar_date = min(
                    (r.bars[0].date for r in reports if r.bars),
                    default=None,
                )
                fed_rates, fed_status = fetch_fed_rate_history_with_cache(
                    cache_path=fed_cache_path,
                    min_date=earliest_bar_date,
                    timeout=12,
                )
                print(f"[利率同步] {fed_status}", file=sys.stderr)
            else:
                FedRateError = fed_mod.FedRateError
                fetch_fed_rate_history = fed_mod.fetch_fed_rate_history
                earliest_bar_date = min(
                    (r.bars[0].date for r in reports if r.bars),
                    default=None,
                )
                try:
                    fed_rates = fetch_fed_rate_history(min_date=earliest_bar_date)
                except FedRateError as exc:
                    print(
                        f"警告: 未能获取美联储利率数据（{exc}），将仅展示股指数据。",
                        file=sys.stderr,
                    )
        except (ModuleNotFoundError, ImportError, AttributeError) as exc:
            print(
                f"警告: 未找到可用的 fed_rates 模块（{exc}），将跳过美联储利率曲线。",
                file=sys.stderr,
            )

    if args.json:
        if len(reports) == 1:
            out_obj = _report_to_json_dict(reports[0])
            if fed_rates is not None:
                out_obj["fed_latest"] = {
                    "date": fed_rates.latest_date,
                    "rate_label": fed_rates.latest_label,
                    "rate_mid": fed_rates.latest_mid,
                }
            print(json.dumps(out_obj, ensure_ascii=False, indent=2))
        else:
            print(
                json.dumps(
                    [_report_to_json_dict(r) for r in reports],
                    ensure_ascii=False,
                    indent=2,
                )
            )
    else:
        for idx, report in enumerate(reports):
            if idx > 0:
                print("\n" + "=" * 60 + "\n")
            print(format_report(report))
        if fed_rates is not None:
            print(
                f"\n美联储目标利率 ({fed_rates.latest_date}): {fed_rates.latest_label} "
                f"(共 {len(fed_rates.nodes)} 个利率节点)"
            )

    if not args.no_dashboard:
        from dashboard import write_dashboard

        output_path = write_dashboard(
            reports, Path(args.output), is_demo=args.demo, fed_rates=fed_rates
        )
        if args.sync_refresh_sec > 0:
            _inject_time_sync_script(output_path, sync_interval_sec=args.sync_refresh_sec)
        if not args.json:
            print(f"\n看板已生成: {output_path.resolve()}")
        if args.open_browser:
            webbrowser.open(output_path.resolve().as_uri())

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="通过 Yahoo Finance 获取纳斯达克及 ETF 数据，计算多维度跌幅并生成交互式 HTML 看板。"
    )
    parser.add_argument(
        "-s",
        "--symbol",
        nargs="+",
        default=DEFAULT_SYMBOLS,
        help="指数/ETF 代码（支持多个，默认 ^IXIC ^NDX VOO DGRO SCHD）。",
    )
    parser.add_argument(
        "-p",
        "--peak",
        type=float,
        default=None,
        help="可选：自定义参考高点，用于计算距离该点位的跌幅。",
    )
    parser.add_argument(
        "--years",
        type=int,
        default=None,
        help="可选：仅拉取最近 N 年的日线数据（默认拉取上市以来全部日线）。",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="nasdaq_dashboard.html",
        help="生成的交互式看板 HTML 路径（默认 nasdaq_dashboard.html）。",
    )
    parser.add_argument(
        "--no-dashboard",
        action="store_true",
        help="仅在终端输出文本/JSON，不生成 HTML 看板文件。",
    )
    parser.add_argument(
        "--open",
        dest="open_browser",
        action="store_true",
        help="生成看板后自动在默认浏览器中打开。",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="以 JSON 格式输出结果（默认不含全量日线数组）。",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="使用内置模拟数据生成离线演示看板（用于无网络时预览界面）。",
    )
    parser.add_argument(
        "--no-fed",
        action="store_true",
        help="跳过从 FRED 拉取美联储联邦基金目标利率走势。",
    )
    parser.add_argument(
        "--cache-dir",
        default=None,
        help="可选：本地历史缓存目录（启用后优先读取缓存并增量更新近期数据）。",
    )
    parser.add_argument(
        "--cloud-store",
        default=None,
        help="可选：云端/共享存储目录路径（保存与读取合并后的日线 JSON 数据）。",
    )
    parser.add_argument(
        "--sync-refresh-sec",
        type=int,
        default=0,
        help="看板时间同步与自动刷新检测间隔（秒，设为 0 禁用强制整页刷新，默认 0）。",
    )
    parser.add_argument(
        "--serve-port",
        type=int,
        default=0,
        help="可选：启动本地 HTTP 服务端口（如 8765），便于网页实时读取无缓存看板。",
    )
    parser.add_argument(
        "--loop-daily-bjt",
        action="store_true",
        help="可选：进入常驻循环，每天北京时间 11:00 自动执行一次更新。",
    )
    args = parser.parse_args(argv)

    server: ThreadingHTTPServer | None = None
    if args.serve_port > 0:
        out_dir = Path(args.output).resolve().parent
        server = _start_local_dashboard_server(out_dir, args.serve_port)
        print(f"[本地服务] http://127.0.0.1:{args.serve_port}/{Path(args.output).name}")

    try:
        if not args.loop_daily_bjt:
            return _run_once(args)

        while True:
            wait_sec = _seconds_until_next_bjt_11()
            next_run = datetime.now(tz=BJT_TZ) + timedelta(seconds=wait_sec)
            print(f"[定时任务] 下次运行时间（北京时间 11:00）: {next_run.strftime('%Y-%m-%d %H:%M:%S')}")
            time.sleep(wait_sec)
            rc = _run_once(args)
            if rc != 0:
                print(f"[定时任务] 本次运行返回非零状态: {rc}", file=sys.stderr)
    except KeyboardInterrupt:
        print("\n[定时任务] 已手动停止。")
        return 0
    finally:
        if server is not None:
            server.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
