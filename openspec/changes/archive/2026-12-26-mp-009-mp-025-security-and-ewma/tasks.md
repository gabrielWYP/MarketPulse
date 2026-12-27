# Tasks: MP-009 + MP-025 — Security scans in CI and EWMA baseline

## 1. Security scans (MP-009)

- [x] 1.1 Write RED tests in `tests/security/test_scan_secrets.py` and `tests/security/test_scan_deps.py`
- [x] 1.2 Extend `scripts/scan-secrets.sh` with optional `<path>` mode and unchanged no-arg mode
- [x] 1.3 Add `scripts/scan-deps.sh` (pip-audit via `uvx`, optional requirements file)
- [x] 1.4 Wire `dep-scan` into `Makefile` `check` and ignore `tests/fixtures/`
- [x] 1.5 GREEN: security scan tests pass (`tests/security`: 3 passed)
- [x] 1.6 Upgrade locked vulnerable dependencies reported by the new dep-scan so `make check` passes

Implementation notes:
- `pip-audit` 2.10.1 rejects `-r -`; stdin is passed via `-r /dev/stdin`.
- `uv export` emits the editable project (`-e .`), which breaks pip-audit's hashed install; `--no-emit-project` is required.
- The new gate found 69 vulnerabilities in 5 locked packages (`certifi`, `filelock`, `urllib3`, `virtualenv`, `pytest` 8.4.2 with fix only in 9.0.3). Lock upgraded to `certifi 2026.11.20`, `filelock 4.7.0`, `packaging 26.4`, `python-discovery 1.9.16`, `urllib3 2.8.1`, `virtualenv 21.19.0`; `pyproject.toml` dev constraint `pytest>=9.0.3,<10` resolves `pytest 9.2.0`. `dep-scan` now reports no known vulnerabilities.

## 2. EWMA baseline (MP-025)

- [x] 2.1 Write RED tests in `tests/baselines/test_naive.py` and update `tests/pipelines/test_c1.py`
- [x] 2.2 Add `BaselineKind.EWMA`, `ewma_span`, `_ewma_center`, EWMA residual branch
- [x] 2.3 Rename report title to `# forecast baseline report`
- [x] 2.4 GREEN: targeted EWMA and C1 pipeline tests pass (`tests/baselines`, `tests/pipelines/test_c1.py`: 6 passed)

Implementation notes:
- EWMA known value `[1..5]`, span 3: center 4.0625, P10 5.2125, P50 5.6875, P90 5.9.
- Persistence and rolling-mean outputs pinned unchanged (BASE-1).

## 3. Verify and close

- [x] 3.1 `make check` green (ruff, format, mypy strict, 76 passed, coverage 90.60%, secret-scan, dep-scan, compose-config)
- [x] 3.2 Update README, backlog, roadmap; sync openspec specs and archive change
- [x] 3.3 Independent verification gate: fix `scan-secrets.sh` path mode silently passing missing/out-of-repository paths; regression tests in `tests/security/test_scan_secrets_paths.py` (git grep exit 0 = match, 1 = clean, >1/error = failed)
