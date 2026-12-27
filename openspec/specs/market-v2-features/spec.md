# Market v2 features

### Requirements

| ID | Requirement |
|---|---|
| FEA-1 | `build_market_v2_features(candles)` MUST require at least 61 one-minute candles, reject mixed instruments/intervals, wrong interval, and duplicate `open_time`; each snapshot has `feature_set_version="market_v2"`, `feature_time=current.close_time`, `availability_time=max(available_at in window)`, `prediction_time=availability_time`. |
| FEA-2 | Feature keys MUST be exactly `log_return_1m`, `log_return_5m`, `log_return_15m`, `log_return_60m`, `log_realized_variance_5m`, `log_realized_variance_15m`, `log_realized_variance_60m`, `parkinson_variance_15m`, `volume_zscore_15m`, `range_fraction_1m`, all finite. |
| FEA-3 | `market_v1` MUST reject non-hourly candles and keep its hourly outputs unchanged. |

### Tests

- `tests/features/test_market_v2.py`, `tests/features/test_market_v1.py`.
