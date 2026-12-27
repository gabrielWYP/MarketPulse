# Intraday baseline pipeline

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
