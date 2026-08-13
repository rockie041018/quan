**NOTICE:**
Here, we provide several home-grown examples. For more tutorials with different topics, please check the repo at https://github.com/AI4Finance-Foundation/FinRL-Tutorials.

## Cryptocurrency ten-bagger backtest

Scan spot pairs for historical ten-times moves within a rolling 24-hour window:

```bash
python examples/crypto_tenbagger_backtest.py --exchange binance --quote USDT \
  --start 2024-01-01 --end 2025-01-01 --timeframe 1h \
  --window-hours 24 --threshold 10
```

The CSV uses an entry candle's close and a later candle's high; the end date is
exclusive. Delisted pairs are absent from the current market list, so pass them
with `--symbols` when needed. Fees, spread, slippage, liquidity constraints and
the ability to fill at the exact high are not modeled. This is historical event
screening, not evidence that a return was tradable or will recur.

The command also reports pairs whose history was empty or failed to download.
Do not interpret those pairs as having no qualifying event: the output is only
complete for the successfully scanned symbols and the history supplied by the
exchange.

For example, in the [link](https://github.com/AI4Finance-Foundation/FinRL-Tutorials/tree/master/1-Introduction/Stock_NeurIPS2018), you can find not only the notebooks, but also the csv files and a trained agent we provide.

<div align="center">
<img align="center" src=https://github.com/AI4Finance-Foundation/FinRL/blob/master/figs/FinRL_Tutorials.png>
</div>
