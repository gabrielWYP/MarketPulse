# EWMA forecast baseline

## Requirements

| ID | Requirement |
|---|---|
| EWMA-1 | `BaselineKind` MUST include `EWMA = "ewma"`. |
| EWMA-2 | `forecast_baseline` MUST accept `ewma_span: int | None = None`; `None` MUST use `rolling_window`. |
| EWMA-3 | EWMA MUST center with an exponentially weighted moving average (`alpha = 2 / (span + 1)`, `e_0 = x_0`) and compute one-step residuals. |
| EWMA-4 | EWMA `model_version` MUST be `"ewma-v1"`. |
| EWMA-5 | Pipeline enumeration MUST include EWMA without signature changes. |
| BASE-1 | PERSISTENCE and ROLLING_MEAN outputs MUST remain unchanged. |

## Scenarios

- **Kind exists**: GIVEN `BaselineKind`; THEN `BaselineKind.EWMA == "ewma"`.
- **Default span**: GIVEN `ewma_span=None` and `rolling_window=7`; WHEN EWMA runs; THEN effective span is 7.
- **Known value**: GIVEN history `[1,2,3,4,5]` and span 3; WHEN forecast is produced; THEN P10/P50/P90 are 5.2125 / 5.6875 / 5.9.
- **Pipeline inclusion**: GIVEN C1 pipeline; WHEN walk-forward completes; THEN results include `ewma`.

## Interfaces

- `forecast_baseline(train, test, *, kind, rolling_window=168, ewma_span=None) -> QuantileForecast`
- `_one_step_residuals(values, kind, *, ewma_span=None)` supports `EWMA`.
- `model_version = f"{kind.value}-v1"`.

## Errors

- `ewma_span < 2`: raise `ValueError`.
- Empty `train` or no rows at `prediction_time`: raise `ValueError`.

## Tests

- `tests/baselines/test_naive.py`: known-value EWMA test, default-span, invalid-span, and unchanged persistence/rolling-mean outputs.
- `tests/pipelines/test_c1.py`: baseline result count and report contents.
