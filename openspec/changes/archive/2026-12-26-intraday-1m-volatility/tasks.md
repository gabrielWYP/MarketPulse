# Tasks: intraday 1-minute volatility track

## 1. Contracts and hourly regression base

- [x] 1.1 RED: contract tests for `ONE_MINUTE`, `interval_duration`, `horizon_minutes`, `LOG_REALIZED_VARIANCE_15M`
- [x] 1.2 GREEN: add interval helper, target horizon mapping, `horizon_minutes` contract; update baselines/trading/tests

## 2. 1m ingestion and quality

- [x] 2.1 RED: ingestion/quality tests for 1m fetch, alignment, cadence, missing minutes
- [x] 2.2 GREEN: generalize client fetch and `validate_candles`; hourly defaults unchanged

## 3. Intraday target and features

- [x] 3.1 RED: 15m target tests and `market_v2` feature tests
- [x] 3.2 GREEN: `build_intraday_realized_targets`, `build_market_v2_features`, `market_v1` hourly guard

## 4. Intraday pipeline and CLI

- [x] 4.1 RED: `IntradayPipeline` backfill/baselines tests + CLI tests
- [x] 4.2 GREEN: implement `IntradayPipeline`, `intraday-run`, artifact writer

## 5. Verify and close

- [x] 5.1 `make check` green; differential check for 24h numerical behavior
- [x] 5.2 Update README/docs, sync openspec specs, archive change, save Engram mirror

## Verification evidence

- `make check`: 96 passed, coverage 92.02%; ruff/format/mypy/secret-scan/dep-scan/compose-config green.
- Differential check (HEAD vs candidate): hourly persistence/rolling-mean forecasts (18 cases) and trading metrics identical after `horizon_hours` → `horizon_minutes` rename (24h = 1440 minutes).
- `market_v2` lookback 61 one-minute candles; intraday baseline experiment: 3 results, 270 evaluations, `horizon_minutes=15`.
- Hourly C1 command/tests unchanged; existing error message "full UTC hours" preserved.
- Independent verification blocker B1 (hourly quality error texts changed by interval generalization) fixed: ONE_HOUR keeps baseline messages (`expected hourly candle is absent`, `batch contains multiple instruments or intervals`, `hourly candle duration is not exactly one hour`, `expected range must align to UTC hours`); guarded by `test_hourly_quality_messages_are_unchanged`.
