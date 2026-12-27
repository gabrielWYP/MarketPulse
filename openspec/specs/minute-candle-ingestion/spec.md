# Minute candle ingestion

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
