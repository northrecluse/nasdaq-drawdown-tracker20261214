"""Fetch, cache, and parse Federal Reserve target interest rate history from FRED."""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import gzip
from http.client import HTTPException
import io
import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import zlib

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
TARGET_RANGE_START_DATE = "2008-12-16"

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/csv,text/plain,*/*",
    "Accept-Encoding": "gzip",
    "Connection": "close",
}

# Pre-2008 single-rate baseline nodes (1990-2008, used when DFEDTAR and cache are unavailable).
BASELINE_PRE_2008_NODES: tuple[tuple[str, float], ...] = (
    ("1990-01-01", 8.25),
    ("1990-07-13", 8.00),
    ("1990-10-29", 7.75),
    ("1990-11-14", 7.50),
    ("1990-12-07", 7.25),
    ("1990-12-19", 7.00),
    ("1991-01-09", 6.75),
    ("1991-02-01", 6.25),
    ("1991-03-08", 6.00),
    ("1991-04-30", 5.75),
    ("1991-08-06", 5.50),
    ("1991-09-13", 5.25),
    ("1991-10-30", 5.00),
    ("1991-11-06", 4.75),
    ("1991-12-06", 4.50),
    ("1991-12-20", 4.00),
    ("1992-04-09", 3.75),
    ("1992-07-02", 3.25),
    ("1992-09-04", 3.00),
    ("1994-02-04", 3.25),
    ("1994-03-22", 3.50),
    ("1994-04-18", 3.75),
    ("1994-05-17", 4.25),
    ("1994-08-16", 4.75),
    ("1994-11-15", 5.50),
    ("1995-02-01", 6.00),
    ("1995-07-06", 5.75),
    ("1995-12-19", 5.50),
    ("1996-01-31", 5.25),
    ("1997-03-25", 5.50),
    ("1998-09-29", 5.25),
    ("1998-10-15", 5.00),
    ("1998-11-17", 4.75),
    ("1999-06-30", 5.00),
    ("1999-08-24", 5.25),
    ("1999-11-16", 5.50),
    ("2000-02-02", 5.75),
    ("2000-03-21", 6.00),
    ("2000-05-16", 6.50),
    ("2001-01-03", 6.00),
    ("2001-01-31", 5.50),
    ("2001-03-20", 5.00),
    ("2001-04-18", 4.50),
    ("2001-05-15", 4.00),
    ("2001-06-27", 3.75),
    ("2001-08-21", 3.50),
    ("2001-09-17", 3.00),
    ("2001-10-02", 2.50),
    ("2001-11-06", 2.00),
    ("2001-12-11", 1.75),
    ("2002-11-06", 1.25),
    ("2003-06-25", 1.00),
    ("2004-06-30", 1.25),
    ("2004-08-10", 1.50),
    ("2004-09-21", 1.75),
    ("2004-11-10", 2.00),
    ("2004-12-14", 2.25),
    ("2005-02-02", 2.50),
    ("2005-03-22", 2.75),
    ("2005-05-03", 3.00),
    ("2005-06-30", 3.25),
    ("2005-08-09", 3.50),
    ("2005-09-20", 3.75),
    ("2005-11-01", 4.00),
    ("2005-12-13", 4.25),
    ("2006-01-31", 4.50),
    ("2006-03-28", 4.75),
    ("2006-05-10", 5.00),
    ("2006-06-29", 5.25),
    ("2007-09-18", 4.75),
    ("2007-10-31", 4.50),
    ("2007-12-11", 4.25),
    ("2008-01-22", 3.50),
    ("2008-01-30", 3.00),
    ("2008-03-18", 2.25),
    ("2008-04-30", 2.00),
    ("2008-10-08", 1.50),
    ("2008-10-29", 1.00),
)

# Built-in target-range baseline nodes (2008-12-16 onward, used when FRED and cache are unavailable).
BASELINE_RANGE_NODES: tuple[tuple[str, float, float], ...] = (
    ("2008-12-16", 0.00, 0.25),
    ("2015-12-17", 0.25, 0.50),
    ("2016-12-15", 0.50, 0.75),
    ("2017-03-16", 0.75, 1.00),
    ("2017-06-15", 1.00, 1.25),
    ("2017-12-14", 1.25, 1.50),
    ("2018-03-22", 1.50, 1.75),
    ("2018-06-14", 1.75, 2.00),
    ("2018-09-27", 2.00, 2.25),
    ("2018-12-20", 2.25, 2.50),
    ("2019-08-01", 2.00, 2.25),
    ("2019-09-19", 1.75, 2.00),
    ("2019-10-31", 1.50, 1.75),
    ("2020-03-03", 1.00, 1.25),
    ("2020-03-16", 0.00, 0.25),
    ("2022-03-17", 0.25, 0.50),
    ("2022-05-05", 0.75, 1.00),
    ("2022-06-16", 1.50, 1.75),
    ("2022-07-28", 2.25, 2.50),
    ("2022-09-22", 3.00, 3.25),
    ("2022-11-03", 3.75, 4.00),
    ("2022-12-15", 4.25, 4.50),
    ("2023-02-02", 4.50, 4.75),
    ("2023-03-23", 4.75, 5.00),
    ("2023-05-04", 5.00, 5.25),
    ("2023-07-27", 5.25, 5.50),
    ("2024-09-19", 4.75, 5.00),
    ("2024-11-08", 4.50, 4.75),
    ("2024-12-19", 4.25, 4.50),
    ("2025-09-18", 4.00, 4.25),
    ("2026-06-18", 3.75, 4.00),
)


class FedRateError(RuntimeError):
    """Raised when Federal Reserve rate data cannot be fetched or parsed."""


@dataclass(frozen=True)
class FedRateNode:
    """A point in the Fed target rate step function (initial anchor or rate change)."""

    date: str
    rate_lower: float
    rate_upper: float
    rate_mid: float
    is_range: bool
    change_bp: int
    action: str
    rate_label: str
    previous_label: str | None = None


@dataclass(frozen=True)
class FedRateHistory:
    """Step-function history of Federal Reserve policy target rates."""

    source: str
    latest_date: str
    latest_label: str
    latest_mid: float
    nodes: list[FedRateNode]


def format_rate_label(lower: float, upper: float, is_range: bool) -> str:
    """Format a rate or target range cleanly, e.g. '4.25%-4.50%' or '6.50%'."""
    if not is_range or abs(upper - lower) < 1e-6:
        return f"{upper:.2f}%"
    return f"{lower:.2f}%-{upper:.2f}%"


def parse_fred_csv(csv_text: str) -> list[tuple[str, float]]:
    """Parse a two-column FRED CSV into sorted (YYYY-MM-DD, float) pairs."""
    rows: list[tuple[str, float]] = []
    reader = csv.reader(io.StringIO(csv_text))
    for idx, cols in enumerate(reader):
        if len(cols) < 2:
            continue
        obs_date = cols[0].strip()
        raw_val = cols[1].strip()
        if idx == 0 and not obs_date[:4].isdigit():
            continue
        if not obs_date or raw_val in ("", ".", "NA", "null"):
            continue
        try:
            val = float(raw_val)
        except ValueError:
            continue
        rows.append((obs_date, val))
    rows.sort(key=lambda item: item[0])
    return rows


def fetch_fred_csv(
    series_id: str,
    timeout: int = 12,
    max_attempts: int = 2,
) -> list[tuple[str, float]]:
    """Download and parse a FRED CSV series with short timeout and bounded retries."""
    url = FRED_CSV_URL.format(series_id=series_id)
    last_error: Exception | None = None

    for attempt in range(max_attempts):
        if attempt > 0:
            time.sleep(0.8 * attempt)
        request = Request(url, headers=DEFAULT_HEADERS)
        try:
            with urlopen(request, timeout=timeout) as response:
                raw_bytes = response.read()
                encoding = (response.headers.get("Content-Encoding") or "").lower()
                if "gzip" in encoding:
                    raw_bytes = gzip.decompress(raw_bytes)
                text = raw_bytes.decode("utf-8")
        except (
            HTTPError,
            URLError,
            HTTPException,
            TimeoutError,
            OSError,
            zlib.error,
            UnicodeDecodeError,
        ) as exc:
            last_error = exc
            continue

        rows = parse_fred_csv(text)
        if not rows:
            raise FedRateError(f"FRED series {series_id} returned no valid observations.")
        return rows

    raise FedRateError(f"Failed to fetch FRED series {series_id}: {last_error}")


def _rebuild_nodes_from_timeline(
    timeline: list[tuple[str, float, float, bool]],
    source: str,
) -> FedRateHistory:
    """Rebuild sorted FedRateNode list and latest summary from timeline tuples."""
    by_date: dict[str, tuple[float, float, bool]] = {}
    for obs_date, lo, hi, is_range in timeline:
        by_date[obs_date] = (round(float(lo), 4), round(float(hi), 4), bool(is_range))

    sorted_dates = sorted(by_date)
    if not sorted_dates:
        raise FedRateError("Combined Federal Reserve rate timeline is empty.")

    nodes: list[FedRateNode] = []
    prev_mid: float | None = None
    prev_label: str | None = None
    prev_pair: tuple[float, float] | None = None

    for obs_date in sorted_dates:
        lower_val, upper_val, is_range = by_date[obs_date]
        mid_val = round((lower_val + upper_val) / 2.0, 4)
        cur_pair = (lower_val, upper_val)
        cur_label = format_rate_label(lower_val, upper_val, is_range)

        if prev_pair is None:
            nodes.append(
                FedRateNode(
                    date=obs_date,
                    rate_lower=lower_val,
                    rate_upper=upper_val,
                    rate_mid=mid_val,
                    is_range=is_range,
                    change_bp=0,
                    action="起始",
                    rate_label=cur_label,
                    previous_label=None,
                )
            )
            prev_mid = mid_val
            prev_label = cur_label
            prev_pair = cur_pair
            continue

        if cur_pair != prev_pair:
            assert prev_mid is not None
            change_bp = int(round((mid_val - prev_mid) * 100.0))
            if change_bp > 0:
                action = "加息"
            elif change_bp < 0:
                action = "降息"
            else:
                action = "调整区间"
            nodes.append(
                FedRateNode(
                    date=obs_date,
                    rate_lower=lower_val,
                    rate_upper=upper_val,
                    rate_mid=mid_val,
                    is_range=is_range,
                    change_bp=change_bp,
                    action=action,
                    rate_label=cur_label,
                    previous_label=prev_label,
                )
            )
            prev_mid = mid_val
            prev_label = cur_label
            prev_pair = cur_pair

    last_date = sorted_dates[-1]
    last_low, last_high, last_is_range = by_date[last_date]
    return FedRateHistory(
        source=source,
        latest_date=last_date,
        latest_label=format_rate_label(last_low, last_high, last_is_range),
        latest_mid=round((last_low + last_high) / 2.0, 4),
        nodes=nodes,
    )


def build_fed_rate_history(
    single_rows: list[tuple[str, float]],
    lower_rows: list[tuple[str, float]],
    upper_rows: list[tuple[str, float]],
) -> FedRateHistory:
    """Combine pre-2008-12-16 DFEDTAR and post-2008-12-16 DFEDTARL/DFEDTARU into change nodes."""
    timeline: list[tuple[str, float, float, bool]] = []

    for obs_date, val in single_rows:
        if obs_date < TARGET_RANGE_START_DATE:
            timeline.append((obs_date, val, val, False))

    lower_map = dict(lower_rows)
    for obs_date, upper_val in upper_rows:
        if obs_date < TARGET_RANGE_START_DATE:
            continue
        lower_val = lower_map.get(obs_date, upper_val)
        timeline.append((obs_date, lower_val, upper_val, True))

    timeline.sort(key=lambda item: item[0])
    return _rebuild_nodes_from_timeline(
        timeline, source="FRED (DFEDTAR / DFEDTARL / DFEDTARU)"
    )


def build_baseline_fed_rate_history() -> FedRateHistory:
    """Build a compact offline baseline covering 1990-2026 target rates."""
    timeline: list[tuple[str, float, float, bool]] = []
    for d, rate in BASELINE_PRE_2008_NODES:
        timeline.append((d, rate, rate, False))
    for d, lo, hi in BASELINE_RANGE_NODES:
        timeline.append((d, lo, hi, True))
    return _rebuild_nodes_from_timeline(
        timeline, source="Built-in Baseline (Offline Fallback)"
    )


def merge_fed_rate_histories(
    base: FedRateHistory | None,
    incoming: FedRateHistory,
    source: str | None = None,
) -> FedRateHistory:
    """Merge two FedRateHistory objects by date and recalculate step-change metadata."""
    timeline: list[tuple[str, float, float, bool]] = []
    if base is not None:
        for n in base.nodes:
            timeline.append((n.date, n.rate_lower, n.rate_upper, n.is_range))
    for n in incoming.nodes:
        timeline.append((n.date, n.rate_lower, n.rate_upper, n.is_range))
    return _rebuild_nodes_from_timeline(
        timeline, source=source or incoming.source or (base.source if base else "FRED")
    )


def load_fed_rate_cache(cache_path: Path) -> FedRateHistory | None:
    """Load cached FedRateHistory JSON if valid."""
    if not cache_path.exists():
        return None
    try:
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        nodes_raw = raw.get("nodes") or []
        if not nodes_raw:
            return None
        nodes = [FedRateNode(**item) for item in nodes_raw]
        return FedRateHistory(
            source=str(raw.get("source") or f"Cache ({cache_path.name})"),
            latest_date=str(raw.get("latest_date") or nodes[-1].date),
            latest_label=str(raw.get("latest_label") or nodes[-1].rate_label),
            latest_mid=float(
                raw.get("latest_mid")
                if raw.get("latest_mid") is not None
                else nodes[-1].rate_mid
            ),
            nodes=nodes,
        )
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return None


def save_fed_rate_cache(cache_path: Path, history: FedRateHistory) -> None:
    """Persist FedRateHistory JSON to disk/cloud_data."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(asdict(history), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def fetch_fed_rate_history(
    min_date: str | None = None,
    timeout: int = 12,
) -> FedRateHistory:
    """Fetch Federal Reserve target rate history from FRED with fast timeouts."""
    single_rows: list[tuple[str, float]] = []
    if min_date is None or min_date < TARGET_RANGE_START_DATE:
        try:
            single_rows = fetch_fred_csv("DFEDTAR", timeout=timeout, max_attempts=1)
        except FedRateError as exc:
            print(
                f"提示: DFEDTAR 跳过或超时（{exc}），继续拉取 DFEDTARL/DFEDTARU。",
                file=sys.stderr,
            )

    lower_rows = fetch_fred_csv("DFEDTARL", timeout=timeout, max_attempts=2)
    upper_rows = fetch_fred_csv("DFEDTARU", timeout=timeout, max_attempts=2)
    return build_fed_rate_history(single_rows, lower_rows, upper_rows)


def fetch_fed_rate_history_with_cache(
    cache_path: Path,
    min_date: str | None = None,
    timeout: int = 12,
) -> tuple[FedRateHistory, str]:
    """Load cached rates first, attempt incremental FRED refresh, and persist updates."""
    cached = load_fed_rate_cache(cache_path)
    base_history = (
        merge_fed_rate_histories(
            build_baseline_fed_rate_history(),
            cached,
            source="Baseline + Cache",
        )
        if cached is not None
        else build_baseline_fed_rate_history()
    )

    try:
        live = fetch_fed_rate_history(min_date=min_date, timeout=timeout)
        merged = merge_fed_rate_histories(
            base_history,
            live,
            source="FRED + Cache Sync",
        )
        old_count = len(cached.nodes) if cached is not None else 0
        old_latest = cached.latest_date if cached is not None else ""
        try:
            save_fed_rate_cache(cache_path, merged)
        except OSError:
            pass
        if len(merged.nodes) > old_count or merged.latest_date != old_latest:
            return (
                merged,
                f"联网增量同步成功 -> 已更新缓存 ({cache_path}, 最新 {merged.latest_date} {merged.latest_label})",
            )
        return merged, f"联网校验完成 -> 利率无新变动，使用缓存 ({cache_path})"
    except FedRateError as exc:
        try:
            save_fed_rate_cache(cache_path, base_history)
        except OSError:
            pass
        if cached is not None:
            return cached, f"FRED 暂时超时（{exc}），已回退使用缓存 ({cache_path})"
        return (
            base_history,
            f"FRED 暂时超时（{exc}），已回退使用内置基线并写入缓存 ({cache_path})",
        )


def build_demo_fed_rate_history() -> FedRateHistory:
    """Build synthetic step-function rate nodes for offline --demo dashboard preview."""
    base = build_baseline_fed_rate_history()
    extra = FedRateNode(
        date="2026-12-11",
        rate_lower=3.75,
        rate_upper=4.00,
        rate_mid=3.875,
        is_range=True,
        change_bp=0,
        action="基准",
        rate_label="3.75%-4.00%",
        previous_label="3.75%-4.00%",
    )
    return merge_fed_rate_histories(
        base,
        FedRateHistory(
            source="Demo Sample (Offline Preview)",
            latest_date=extra.date,
            latest_label=extra.rate_label,
            latest_mid=extra.rate_mid,
            nodes=[extra],
        ),
        source="Demo Sample (Offline Preview)",
    )
