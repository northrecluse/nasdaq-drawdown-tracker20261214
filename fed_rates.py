"""Fetch and parse Federal Reserve target interest rate history from FRED."""

from __future__ import annotations

import csv
from dataclasses import dataclass
import gzip
from http.client import HTTPException
import io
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
    timeout: int = 45,
    max_attempts: int = 5,
) -> list[tuple[str, float]]:
    """Download and parse a FRED CSV series with gzip and exponential backoff retries."""
    url = FRED_CSV_URL.format(series_id=series_id)
    last_error: Exception | None = None

    for attempt in range(max_attempts):
        if attempt > 0:
            time.sleep(min(8.0, 1.2 * (2 ** (attempt - 1))))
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
    if not timeline:
        raise FedRateError("Combined Federal Reserve rate timeline is empty.")

    nodes: list[FedRateNode] = []
    prev_mid: float | None = None
    prev_label: str | None = None
    prev_pair: tuple[float, float] | None = None

    for obs_date, lower_val, upper_val, is_range in timeline:
        mid_val = round((lower_val + upper_val) / 2.0, 4)
        cur_pair = (round(lower_val, 4), round(upper_val, 4))
        cur_label = format_rate_label(lower_val, upper_val, is_range)

        if prev_pair is None:
            nodes.append(
                FedRateNode(
                    date=obs_date,
                    rate_lower=round(lower_val, 4),
                    rate_upper=round(upper_val, 4),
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
                    rate_lower=round(lower_val, 4),
                    rate_upper=round(upper_val, 4),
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

    last_date, last_low, last_high, last_is_range = timeline[-1]
    latest_mid = round((last_low + last_high) / 2.0, 4)
    latest_label = format_rate_label(last_low, last_high, last_is_range)

    return FedRateHistory(
        source="FRED (DFEDTAR / DFEDTARL / DFEDTARU)",
        latest_date=last_date,
        latest_label=latest_label,
        latest_mid=latest_mid,
        nodes=nodes,
    )


def fetch_fed_rate_history(
    min_date: str | None = None,
    timeout: int = 45,
) -> FedRateHistory:
    """Fetch Federal Reserve target rate history from FRED with DFEDTAR timeout fallback."""
    single_rows: list[tuple[str, float]] = []
    if min_date is None or min_date < TARGET_RANGE_START_DATE:
        try:
            single_rows = fetch_fred_csv("DFEDTAR", timeout=timeout, max_attempts=4)
        except FedRateError as exc:
            print(
                f"警告: DFEDTAR 拉取失败（{exc}），将降级仅使用 2008-12-16 后的目标利率区间。",
                file=sys.stderr,
            )
            single_rows = []

    lower_rows = fetch_fred_csv("DFEDTARL", timeout=timeout, max_attempts=5)
    upper_rows = fetch_fred_csv("DFEDTARU", timeout=timeout, max_attempts=5)
    return build_fed_rate_history(single_rows, lower_rows, upper_rows)


def build_demo_fed_rate_history() -> FedRateHistory:
    """Build synthetic step-function rate nodes for offline --demo dashboard preview."""
    sample_changes = [
        ("2020-01-02", 1.50, 1.75),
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
    ]
    lower_rows = [(d, lo) for d, lo, _ in sample_changes] + [("2026-12-11", 3.75)]
    upper_rows = [(d, hi) for d, _, hi in sample_changes] + [("2026-12-11", 4.00)]
    history = build_fed_rate_history([], lower_rows, upper_rows)
    return FedRateHistory(
        source="Demo Sample (Offline Preview)",
        latest_date=history.latest_date,
        latest_label=history.latest_label,
        latest_mid=history.latest_mid,
        nodes=history.nodes,
    )
