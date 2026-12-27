# Proposal: intraday 1-minute volatility track (15-minute realized variance)

## Intent

Add a short-horizon volatility forecasting track on 1-minute Binance candles so
MarketPulse can produce up-to-date 15-minute-ahead volatility forecasts for
BTCUSDT, ETHUSDT, and QQQUSDT, alongside the existing hourly C1 baseline
pipeline. Keep the hourly pipeline and its artifacts unchanged.

## Scope

### In Scope

- 1-minute candle contract and ingestion (`CandleInterval.ONE_MINUTE`,
  interval-aware `fetch_closed_candles`, interval-aware quality validation).
- New target `LOG_REALIZED_VARIANCE_15M` over the next 15 one-minute returns,
  materialized only after the horizon closes; skipped on gapped windows.
- `QuantileForecast.horizon_minutes` replacing `horizon_hours`; target-derived
  horizon in `forecast_baseline`; trading policy scheduling/annualization in
  minutes (24h values unchanged).
- `market_v2` feature builder on 1m candles (61-candle lookback; returns and
  realized variance over 1/5/15/60m, parkinson variance 15m, volume zscore
  15m, range fraction 1m).
- `IntradayPipeline` (backfill + baselines with existing `BaselineKind` and
  walk-forward) and CLI `intraday-run`.
- Tests for every new behavior plus regression guards for hourly C1 and
  persistence/rolling-mean/EWMA outputs.

### Out of Scope

- 15s/1s bars, websocket/trades/order-book ingestion, microstructure features.
- Dedicated feature store or Redis.
- Non-baseline models on 1m (LightGBM/GARCH) and online serving implementation.
- Forward-return/trading diagnostics for the 15m target.

## Approach

Parallel track rather than generalizing C1: add interval-parameterized pieces
to shared contracts/ingestion/quality, add a dedicated `IntradayPipeline` and
`market_v2` builder, and keep `C1Pipeline`/`market_v1` hourly behavior
byte-identical. `horizon_minutes` is the one shared-contract rename required to
represent sub-hour forecasts cleanly.

## Capabilities

- `minute-candle-ingestion`
- `intraday-realized-targets`
- `market-v2-features`
- `intraday-baseline-pipeline`

## Risks

- `horizon_hours` → `horizon_minutes` touches evaluation artifacts/tests; 24h
  numeric behavior must stay identical (tests + differential check).
- 1m data is 60x hourly rows; default intraday walk-forward config must avoid
  accidental huge runs in tests (tests pass small configs).
- QQQUSDT session gaps: target builder skips non-consecutive windows.
- Existing hourly ingestion/quality error messages and behavior must remain
  unchanged; covered by existing tests.

## Success Criteria

- `make check` green with new tests and coverage ≥ 90%.
- 1m backfill persists `interval=1m` partitions and validates cadence.
- Intraday baselines produce 3 model results (one target) with
  `horizon_minutes=15`, report `# forecast baseline report`.
- Hourly C1 tests and persistence/rolling-mean outputs unchanged.
