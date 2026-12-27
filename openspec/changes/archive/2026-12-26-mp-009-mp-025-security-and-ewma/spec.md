# MP-009 + MP-025 Specification

## security-scans

### Requirements

| ID | Requirement |
|---|---|
| SEC-1 | `scripts/scan-deps.sh` MUST audit locked dependencies with `uv export --frozen --all-groups --no-emit-project | uvx pip-audit -r /dev/stdin` and exit non-zero on vulnerabilities or audit errors. `pip-audit` 2.10.1 rejects `-r -` and the editable project line breaks hashed installs, so `/dev/stdin` and `--no-emit-project` are required. |
| SEC-2 | `scripts/scan-secrets.sh <path>` MUST scan only `<path>` while keeping the existing `git grep` pattern; invocation without `<path>` MUST keep current behavior. A missing or out-of-repository path MUST fail explicitly. |
| SEC-3 | `make check` MUST run `secret-scan` and `dep-scan` before `compose-config`. |
| SEC-4 | `tests/security/` MUST prove detection: one test fails `scan-deps.sh` on a vulnerable fixture, another fails `scan-secrets.sh` on a simulated secret. |

#### Scenarios

- **Clean run**: GIVEN no vulnerable packages; WHEN `make check` runs; THEN `scan-deps.sh` exits 0 and logs passed.
- **Vulnerable fixture**: GIVEN a requirements file with `django==2.2.0`; WHEN `scan-deps.sh` reads it; THEN it exits 1 and logs failed.
- **Path scan**: GIVEN `tests/fixtures/secret.txt` with `ghp_...`; WHEN `./scripts/scan-secrets.sh tests/fixtures` runs; THEN it exits 1 listing the match.

### Interfaces

- `scan-deps.sh`: no args, stdin requirements, stdout `{"event":"dep_scan","status":"passed|failed"}`.
- `scan-secrets.sh [path]`: optional path, `git grep` pattern, exits 1 on match.
- `Makefile`: `dep-scan` target; `check` depends on it.

### Errors

- Missing `uvx` or network failure: non-zero exit, CI fails.
- Fixture leakage risk: generate secret fixtures at test time; `.gitignore` excludes them.

### Tests

- `tests/security/test_scan_deps.py`: assert vulnerable fixture fails.
- `tests/security/test_scan_secrets.py`: assert simulated secret is detected.

## ewma-forecast-baseline

### Requirements

| ID | Requirement |
|---|---|
| EWMA-1 | `BaselineKind` MUST include `EWMA = "ewma"`. |
| EWMA-2 | `forecast_baseline` MUST accept `ewma_span: int | None = None`; `None` MUST use `rolling_window`. |
| EWMA-3 | EWMA MUST center with an exponentially weighted moving average and compute one-step residuals. |
| EWMA-4 | EWMA `model_version` MUST be `"ewma-v1"`. |
| EWMA-5 | Pipeline enumeration MUST include EWMA without signature changes. |
| BASE-1 | PERSISTENCE and ROLLING_MEAN outputs MUST remain unchanged. |

#### Scenarios

- **Kind exists**: GIVEN `BaselineKind`; THEN `BaselineKind.EWMA == "ewma"`.
- **Default span**: GIVEN `ewma_span=None` and `rolling_window=7`; WHEN EWMA runs; THEN effective span is 7.
- **Known value**: GIVEN history `[1,2,3,4,5]` and span 3; WHEN forecast is produced; THEN P50 matches expected EWMA center plus median residual.
- **Pipeline inclusion**: GIVEN C1 pipeline; WHEN walk-forward completes; THEN results include `ewma`.

### Interfaces

- `forecast_baseline(train, test, *, kind, rolling_window=168, ewma_span=None) -> QuantileForecast`
- `_one_step_residuals(values, kind)` supports `EWMA`.
- `model_version = f"{kind.value}-v1"`.

### Errors

- `ewma_span < 2`: raise `ValueError`.
- Empty `train` or no rows at `prediction_time`: raise `ValueError`.

### Tests

- `tests/baselines/test_naive.py`: known-value EWMA test.
- `tests/pipelines/test_c1.py`: update count 4→6; assert `"ewma"` in report.

## forecast-baseline-report

### Requirements

| ID | Requirement |
|---|---|
| RPT-1 | `render_baseline_report` MUST use title `# forecast baseline report` instead of `# C1 baseline report`. |
| RPT-2 | Table schema and formatting MUST remain unchanged. |

#### Scenarios

- **Title**: GIVEN results list; WHEN rendered; THEN markdown starts with `# forecast baseline report`.
- **Table preserved**: GIVEN existing rows; WHEN rendered; THEN columns and formats match prior output.

### Interfaces

- `render_baseline_report(results, *, dataset_sha256) -> str`

### Tests

- Update `tests/pipelines/test_c1.py`: assert `"forecast baseline report"` in report.

## Traceability

- MP-009: SEC-1..SEC-4
- MP-025: EWMA-1..EWMA-5, RPT-1, RPT-2
