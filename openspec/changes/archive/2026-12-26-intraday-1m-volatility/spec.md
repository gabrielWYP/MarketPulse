# Intraday 1-minute volatility specification

## minute-candle-ingestion

### Requirements

| ID | Requirement |
|---|---|
| MIN-1 | `CandleInterval` MUST include `ONE_MINUTE = "1m"`; `interval_duration(interval)` MUST return one hour for `ONE_HOUR` and one minute for `ONE_MINUTE`. |
| MIN-2 | `BinanceUsdMClient.fetch_closed_candles(instrument, *, interval, start, end, observed_at=None)` MUST request `interval=interval.value`, advance pagination by the interval duration, and keep only candles in `[start, end)` closed by `observed_at`. `fetch_closed_hourly_candles` MUST keep its current behavior. |
| MIN-3 | `validate_candles(..., interval=CandleInterval.ONE_HOUR)` MUST validate cadence, missing candles, duplicates, and range coverage using the interval step; the report `interval` MUST equal the validated interval. Default MUST remain `ONE_HOUR`. |
| MIN-4 | Range bounds MUST align to the interval duration in UTC (hourly to full hours, 1m to full minutes); hourly alignment error behavior MUST remain "full UTC hours". |

### Scenarios

- **1m fetch**: GIVEN a 1m range `[start, start+2m)`; WHEN `fetch_closed_candles(interval=ONE_MINUTE)` runs; THEN returned candles have `interval=1m`, `close_time=open_time+1m`, and the request used `interval=1m`.
- **1m quality**: GIVEN 3 consecutive 1m candles; WHEN validated with `interval=ONE_MINUTE`; THEN no findings; a missing minute is a `MISSING_CANDLE`.
- **Hourly unchanged**: existing hourly fetch/quality calls behave and error identically.

### Tests

- `tests/ingestion/test_binance_usdm.py`, `tests/quality/test_candles.py`,
  `tests/contracts/test_market.py`.

## intraday-realized-targets

### Requirements

| ID | Requirement |
|---|---|
| TGT-1 | `ForecastTarget` MUST include `LOG_REALIZED_VARIANCE_15M = "log_realized_variance_15m"`; every `ForecastTarget` MUST expose `horizon_minutes` (24h targets 1440, 1h 60, 4h 240, 15m 15). |
| TGT-2 | `build_intraday_realized_targets(candles, *, horizon_minutes=15)` MUST emit `RealizedTarget(target=LOG_REALIZED_VARIANCE_15M)` for each consecutive 15-minute window (`target_end - target_start == 15m`, `computed_at >= target_end`, value = `log_realized_variance` of closes), skip gapped windows, require `ONE_MINUTE` candles, and reject `horizon_minutes != 15`. |
| TGT-3 | `QuantileForecast` MUST carry `horizon_minutes: int` (`> 0`, `<= 10080`) instead of `horizon_hours`; `forecast_baseline` MUST set `horizon_minutes = test.target.horizon_minutes`. |
| TGT-4 | Paper-trading policy MUST use `forecast.horizon_minutes` for non-overlapping entry scheduling and annualization; 24h numeric behavior MUST remain unchanged. |

### Scenarios

- **15m target**: GIVEN 20 consecutive 1m candles; WHEN targets are built; THEN 5 variance targets exist, the first span is 15 minutes and `computed_at >= target_end`.
- **Gap skipped**: a missing minute breaks the window (no target for that start).
- **Forecast horizon**: EWMA forecast for 24h target has `horizon_minutes=1440`; for 15m target has `horizon_minutes=15`.

### Tests

- `tests/targets/test_intraday_targets.py`, `tests/contracts/test_forecasts.py`,
  `tests/baselines/test_naive.py`, `tests/backtesting/test_trading.py`.

## market-v2-features

### Requirements

| ID | Requirement |
|---|---|
| FEA-1 | `build_market_v2_features(candles)` MUST require at least 61 one-minute candles, reject mixed instruments/intervals, wrong interval, and duplicate `open_time`; each snapshot has `feature_set_version="market_v2"`, `feature_time=current.close_time`, `availability_time=max(available_at in window)`, `prediction_time=availability_time`. |
| FEA-2 | Feature keys MUST be exactly `log_return_1m`, `log_return_5m`, `log_return_15m`, `log_return_60m`, `log_realized_variance_5m`, `log_realized_variance_15m`, `log_realized_variance_60m`, `parkinson_variance_15m`, `volume_zscore_15m`, `range_fraction_1m`, all finite. |
| FEA-3 | `market_v1` MUST reject non-hourly candles and keep its hourly outputs unchanged. |

### Tests

- `tests/features/test_market_v2.py`, `tests/features/test_market_v1.py`.

## intraday-baseline-pipeline

### Requirements

| ID | Requirement |
|---|---|
| PIPE-1 | `IntradayPipeline.backfill(instrument, *, start, end)` MUST validate the contract, fetch 1m candles, validate with `interval=ONE_MINUTE`, observe metrics, and persist manifests with `interval=1m`. |
| PIPE-2 | `IntradayPipeline.run_baselines(candles, *, cutoff, walk_forward=None)` MUST build `market_v2` features and 15m targets per instrument, build the dataset with `dataset_version="market-v2"` and target `LOG_REALIZED_VARIANCE_15M`, evaluate all `BaselineKind` via walk-forward, render the report/charts, and return `BaselineExperiment`. Default config: train 7 days, test/step 1 day, purge 15, rolling window 1440 rows. |
| PIPE-3 | CLI `intraday-run --start --end [--output-dir artifacts/intraday]` MUST accept minute-aligned UTC bounds, backfill all `INITIAL_UNIVERSE` instruments, run baselines with `cutoff=end`, write `baseline-report.md`, `market-data.prom`, `dataset-manifests.json`, `evaluations.jsonl`, and charts, and log `intraday_complete`. |
| PIPE-4 | Existing `c1-run` hourly command and C1 baseline behavior MUST remain unchanged. |

### Scenarios

- **End-to-end intraday**: GIVEN synthetic 1m candles; WHEN `run_baselines` runs with a small fold config; THEN 3 results (persistence, rolling_mean, ewma), report includes `# forecast baseline report`, `ewma`, `market-v2` manifest, all forecasts have `horizon_minutes=15`.
- **No folds**: too few rows raises `ValueError`.
- **CLI**: `intraday-run` writes the artifact set and logs `intraday_complete`.

### Tests

- `tests/pipelines/test_intraday.py`, `tests/test_cli.py`.
