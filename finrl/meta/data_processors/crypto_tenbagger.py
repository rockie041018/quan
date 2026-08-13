"""Find historical cryptocurrency ten-bagger windows without look-ahead."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, Sequence


@dataclass(frozen=True)
class TenbaggerEvent:
    symbol: str
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_high: float
    multiple: float


@dataclass(frozen=True)
class ScanFailure:
    """A symbol that could not be included in a scan."""

    symbol: str
    error: str


@dataclass(frozen=True)
class ScanResult:
    """Events plus coverage information needed to interpret the result."""

    events: list[TenbaggerEvent]
    scanned_symbols: list[str]
    empty_symbols: list[str]
    failures: list[ScanFailure]


def find_tenbagger_events(
    candles: Sequence[Sequence[float]],
    symbol: str,
    window_ms: int = 86_400_000,
    threshold: float = 10.0,
) -> list[TenbaggerEvent]:
    """Return the first threshold crossing for each non-overlapping run.

    Candles use CCXT's timestamp/open/high/low/close/volume layout. An entry
    uses a candle close and an exit uses a later candle high. After a hit,
    entries through that exit are discarded to avoid counting an overlapping
    run as many independent wins.
    """
    if window_ms <= 0:
        raise ValueError("window_ms must be positive")
    if threshold <= 1:
        raise ValueError("threshold must be greater than 1")

    eligible: deque[Sequence[float]] = deque()
    events = []
    for candle in sorted(candles, key=lambda row: row[0]):
        if len(candle) < 5:
            raise ValueError("each candle must contain timestamp and OHLC values")
        timestamp, high = int(candle[0]), float(candle[2])
        while eligible and timestamp - int(eligible[0][0]) > window_ms:
            eligible.popleft()
        qualifying = [
            entry
            for entry in eligible
            if float(entry[4]) > 0 and high / float(entry[4]) >= threshold
        ]
        if qualifying:
            entry = min(qualifying, key=lambda row: float(row[4]))
            entry_price = float(entry[4])
            events.append(
                TenbaggerEvent(
                    symbol,
                    _utc_datetime(int(entry[0])),
                    _utc_datetime(timestamp),
                    entry_price,
                    high,
                    high / entry_price,
                )
            )
            eligible.clear()
        eligible.append(candle)
    return events


def load_ohlcv_range(
    exchange,
    symbol: str,
    timeframe: str,
    since_ms: int,
    until_ms: int,
    page_size: int = 1000,
) -> list[list[float]]:
    """Fetch and de-duplicate paginated CCXT candles in ``[since, until)``."""
    if since_ms >= until_ms:
        raise ValueError("start must be earlier than end")
    timeframe_ms = int(exchange.parse_timeframe(timeframe) * 1000)
    cursor = since_ms
    rows = {}
    while cursor < until_ms:
        page = exchange.fetch_ohlcv(
            symbol, timeframe=timeframe, since=cursor, limit=page_size
        )
        if not page:
            break
        for row in page:
            timestamp = int(row[0])
            if since_ms <= timestamp < until_ms:
                rows[timestamp] = row
        next_cursor = int(page[-1][0]) + timeframe_ms
        if next_cursor <= cursor:
            break
        cursor = next_cursor
        if int(page[-1][0]) >= until_ms:
            break
    return [rows[key] for key in sorted(rows)]


def scan_symbols(
    exchange,
    symbols: Iterable[str],
    timeframe: str,
    since_ms: int,
    until_ms: int,
    window_ms: int,
    threshold: float,
) -> ScanResult:
    """Scan symbols while preserving failures and empty-history coverage.

    A market-data error for one pair must not erase a long batch result.  The
    caller receives explicit coverage metadata instead of silently treating
    unavailable history as "no ten-bagger event".
    """
    events = []
    scanned_symbols = []
    empty_symbols = []
    failures = []
    for symbol in symbols:
        try:
            candles = load_ohlcv_range(exchange, symbol, timeframe, since_ms, until_ms)
        except Exception as error:  # CCXT exchange errors differ by venue.
            failures.append(ScanFailure(symbol, f"{type(error).__name__}: {error}"))
            continue
        scanned_symbols.append(symbol)
        if not candles:
            empty_symbols.append(symbol)
        events.extend(find_tenbagger_events(candles, symbol, window_ms, threshold))
    return ScanResult(
        events=sorted(events, key=lambda event: event.multiple, reverse=True),
        scanned_symbols=scanned_symbols,
        empty_symbols=empty_symbols,
        failures=failures,
    )


def _utc_datetime(timestamp_ms: int) -> datetime:
    return datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
