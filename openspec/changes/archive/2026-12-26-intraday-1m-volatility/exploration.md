# Exploration: intraday 1-minute volatility track

## Current State

- C1 pipeline is hourly-only: `CandleInterval.ONE_HOUR` is the only enum value;
  `BinanceUsdMClient.fetch_closed_hourly_candles` hardcodes `interval=1h` and
  hourly pagination; `validate_candles` hardcodes one-hour cadence and range
  alignment; `RawCandleLake` already partitions by source/instrument/interval/
  UTC date.
- Targets: `build_realized_targets` supports only `horizon_hours == 24` and
  emits both `FORWARD_LOG_RETURN_24H` and `LOG_REALIZED_VARIANCE_24H`.
- Forecast contract: `QuantileForecast.horizon_hours` is an integer hour field;
  `forecast_baseline` hardcodes `horizon_hours=24`; trading policy uses
  `horizon_hours` for non-overlapping scheduling and Sharpe annualization.
- Features: `market_v1` uses 25 hourly candles and hourly-window features.
- `C1Pipeline.run_baselines` iterates `BaselineKind` (persistence, rolling
  mean, EWMA) with walk-forward row configs; report title is
  `# forecast baseline report`.
- Verified against Binance USD-M API: `klines` rejects `interval=15s` and
  `interval=1s` with `-1120 Invalid interval`; minimum is `1m`.

## Affected Areas

- `src/marketpulse/contracts/market.py` — `ONE_MINUTE`, interval duration helper.
- `src/marketpulse/contracts/forecasts.py` — `LOG_REALIZED_VARIANCE_15M`,
  `horizon_minutes`, target horizon mapping.
- `src/marketpulse/ingestion/binance_usdm.py` — generalized interval fetch.
- `src/marketpulse/quality/candles.py` — interval-aware cadence/range checks.
- `src/marketpulse/targets/realized_volatility.py` — 15m intraday target builder.
- `src/marketpulse/features/market_v2.py` (new) — 1m feature set.
- `src/marketpulse/pipelines/intraday.py` (new) — intraday backfill/baselines.
- `src/marketpulse/baselines/naive.py`, `backtesting/trading.py` — horizon from
  target / `horizon_minutes`.
- `src/marketpulse/cli.py` — `intraday-run` command.
- `tests/` — contracts, ingestion, quality, targets, features, baselines,
  pipelines, CLI, factories.
