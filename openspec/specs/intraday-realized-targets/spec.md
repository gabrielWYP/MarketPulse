# Intraday realized targets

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
