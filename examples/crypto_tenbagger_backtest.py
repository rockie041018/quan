"""Scan an exchange for historical large-move cryptocurrency windows."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path

import ccxt

from finrl.meta.data_processors.crypto_tenbagger import scan_symbols


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Find rolling crypto N-times moves")
    parser.add_argument("--exchange", default="binance")
    parser.add_argument("--quote", default="USDT")
    parser.add_argument("--start", required=True, help="UTC date, YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="exclusive UTC date")
    parser.add_argument("--timeframe", default="1h")
    parser.add_argument("--window-hours", type=float, default=24)
    parser.add_argument("--threshold", type=float, default=10)
    parser.add_argument("--symbols", nargs="*", help="explicit CCXT symbols")
    parser.add_argument("--limit-symbols", type=int)
    parser.add_argument("--output", type=Path, default=Path("tenbaggers.csv"))
    return parser.parse_args()


def utc_ms(value: str) -> int:
    parsed = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return int(parsed.timestamp() * 1000)


def main() -> None:
    args = parse_args()
    exchange_class = getattr(ccxt, args.exchange, None)
    if exchange_class is None:
        raise SystemExit(f"Unknown CCXT exchange: {args.exchange}")
    exchange = exchange_class({"enableRateLimit": True})
    markets = exchange.load_markets()
    symbols = args.symbols or sorted(
        symbol
        for symbol, market in markets.items()
        if market.get("spot")
        and market.get("active", True)
        and market.get("quote") == args.quote
    )
    if args.limit_symbols:
        symbols = symbols[: args.limit_symbols]
    result = scan_symbols(
        exchange,
        symbols,
        args.timeframe,
        utc_ms(args.start),
        utc_ms(args.end),
        int(args.window_hours * 3_600_000),
        args.threshold,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(
            [
                "symbol",
                "entry_time_utc",
                "exit_time_utc",
                "entry_close",
                "exit_high",
                "multiple",
            ]
        )
        for event in result.events:
            writer.writerow(
                [
                    event.symbol,
                    event.entry_time.isoformat(),
                    event.exit_time.isoformat(),
                    event.entry_price,
                    event.exit_high,
                    round(event.multiple, 4),
                ]
            )
    print(
        f"Requested {len(symbols)} symbols; scanned {len(result.scanned_symbols)}; "
        f"found {len(result.events)} events."
    )
    if result.empty_symbols:
        print(f"No candles in range: {len(result.empty_symbols)} symbols.")
    if result.failures:
        print(f"Failed: {len(result.failures)} symbols:")
        for failure in result.failures:
            print(f"  {failure.symbol}: {failure.error}")
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
