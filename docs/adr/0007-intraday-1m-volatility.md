# ADR 0007: Intraday 1-minute volatility track

- Status: Accepted
- Date: 2026-12-26

## Context

ADR-0006 had set the hourly realized-volatility forecast (1h candles, 24h
horizon, one forecast per closed hour) as the serving cadence. The user wants
a short-horizon volatility track that reacts to market moves continuously on
1-minute candles, close to a high-frequency monitoring experience, without
pretending to be HFT. Binance USD-M `klines` rejects `15s`/`1s` (`-1120
Invalid interval`); 1m is the finest bar interval available over REST, while
sub-minute bars would require building bars from trades/streams and order-book
data.

## Decision

1. **Add a parallel 1-minute track; keep the hourly C1 pipeline intact.**
   `CandleInterval` gains `ONE_MINUTE = "1m"` and interval duration is derived
   per interval. Hourly C1 behavior and artifacts remain unchanged.
2. **Target: 15-minute realized variance.** New `ForecastTarget.
   LOG_REALIZED_VARIANCE_15M`: log realized variance of the next 15
   one-minute log returns, materialized only after the horizon closes
   (`target_end <= computed_at`). No forward-return/trading diagnostic for
   this track yet.
3. **Forecast contract uses `horizon_minutes`.** `QuantileForecast` replaces
   `horizon_hours` with `horizon_minutes` (target-derived: 1440 for 24h
   targets, 15 for `LOG_REALIZED_VARIANCE_15M`); trading policy scheduling and
   annualization use minutes (24h numeric behavior unchanged). Baselines
   derive the horizon from `ForecastTarget`.
4. **Features `market_v2`** are built from closed 1-minute candles with a
   61-candle lookback: returns and log realized variance over 1/5/15/60m
   windows, parkinson variance 15m, volume zscore 15m, range fraction 1m.
   `market_v1` remains hourly and rejects non-hourly inputs.
5. **Baselines and pipeline.** New `IntradayPipeline` fetches/validates/persists
   1m candles (`interval=1m`) and runs the existing `BaselineKind` models
   (persistence, rolling mean, EWMA) through the same walk-forward machinery
   with minute rows; default config trains on 7 days, tests/steps 1 day,
   purge 15 rows, rolling window 1440 rows (24h). New CLI `intraday-run`.
6. **No dedicated feature store.** Reuse the point-in-time contracts and
   shared feature builders; serving will use a bounded serving snapshot and
   feature logging per prediction. A platform feature store/Redis remains
   optional and deferred.
7. **Cadence and caching.** Predictions can be refreshed on every closed 1m
   candle (event-driven or lazy per cutoff). The 24h TTL applies only to
   ephemeral caches; the prediction ledger is retained as the system of record
   for audit, monitoring, and delayed ground truth.
8. **Storage on the OCI VM.** All data, artifacts, volumes, and caches live
   under `/mnt/tesis_data` (never the 30 GiB root disk).

## Out of scope

- 15-second/1-second bars, websocket streaming ingestion, trades/aggTrade
  capture, order-book/microstructure features, and true HFT execution.
- Dedicated online feature store/Redis infrastructure.
- Non-baseline models for the 1m track (LightGBM, GARCH, etc.) and the
  online serving implementation (follows ADR-0006).

## Consequences

- `QuantileForecast` serialized field changes from `horizon_hours` to
  `horizon_minutes`; evaluations and tests are updated together.
- 1m data volume grows to ~4,320 candles/day for the three assets; Parquet
  storage stays small, but training/backtests use 60x more rows per period
  and must stay within the 4 vCPU ARM VM and `/mnt/tesis_data` budget.
- QQQUSDT gaps/sessions must be skipped by the target builder like the hourly
  target does; missing 1m candles are quality errors on backfill.
- ADR-0006 decision 3 ("sub-hour updates out of scope") is amended for this
  new track; online serving decisions remain those of ADR-0006.
