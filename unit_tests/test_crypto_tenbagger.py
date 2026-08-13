from __future__ import annotations

import pytest

from finrl.meta.data_processors.crypto_tenbagger import (
    find_tenbagger_events,
    load_ohlcv_range,
    scan_symbols,
)

HOUR = 3_600_000


def candle(hour: int, close: float, high: float | None = None) -> list[float]:
    high = close if high is None else high
    return [hour * HOUR, close, high, close, close, 1]


def test_finds_crossing_inside_window_and_uses_close_as_entry() -> None:
    events = find_tenbagger_events(
        [candle(0, 2), candle(23, 15, 21), candle(25, 25)], "MOON/USDT"
    )
    assert len(events) == 1
    assert events[0].entry_price == 2
    assert events[0].exit_high == 21
    assert events[0].multiple == 10.5


def test_does_not_match_entry_outside_window() -> None:
    assert not find_tenbagger_events([candle(0, 1), candle(25, 2, 11)], "LATE/USDT")


def test_rejects_invalid_parameters() -> None:
    with pytest.raises(ValueError, match="window_ms"):
        find_tenbagger_events([], "BAD/USDT", window_ms=0)
    with pytest.raises(ValueError, match="threshold"):
        find_tenbagger_events([], "BAD/USDT", threshold=1)


class FakeExchange:
    def parse_timeframe(self, timeframe: str) -> int:
        return 3600

    def fetch_ohlcv(self, symbol, timeframe, since, limit):
        rows = [candle(0, 1), candle(1, 2), candle(2, 3), candle(3, 4)]
        return [row for row in rows if row[0] >= since][:2]


def test_load_ohlcv_range_paginates_and_honors_exclusive_end() -> None:
    rows = load_ohlcv_range(FakeExchange(), "TEST/USDT", "1h", 0, 3 * HOUR)
    assert [row[0] for row in rows] == [0, HOUR, 2 * HOUR]


class PartlyFailingExchange(FakeExchange):
    def fetch_ohlcv(self, symbol, timeframe, since, limit):
        if symbol == "BROKEN/USDT":
            raise RuntimeError("rate limited")
        if symbol == "EMPTY/USDT":
            return []
        return super().fetch_ohlcv(symbol, timeframe, since, limit)


def test_scan_reports_failures_and_empty_histories_without_aborting() -> None:
    result = scan_symbols(
        PartlyFailingExchange(),
        ["TEST/USDT", "EMPTY/USDT", "BROKEN/USDT"],
        "1h",
        0,
        3 * HOUR,
        24 * HOUR,
        10,
    )

    assert result.scanned_symbols == ["TEST/USDT", "EMPTY/USDT"]
    assert result.empty_symbols == ["EMPTY/USDT"]
    assert result.failures[0].symbol == "BROKEN/USDT"
    assert "rate limited" in result.failures[0].error
