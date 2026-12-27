# Exploration: MP-009 + MP-025 — Security scans in CI and EWMA baseline

## Current State

### CI (MP-009)
- Single workflow `.github/workflows/ci.yml` runs on PR + push to `main`; executes `make check` on `ubuntu-latest` with `uv sync --frozen --all-groups`.
- `make check` = `ruff check` + `ruff format --check` + `mypy` + `pytest --cov` (fail_under=90) + `secret-scan` + `compose-config`.
- Secret scan exists: `scripts/scan-secrets.sh` greps tracked files (`git grep`) for AWS keys, GitHub tokens, and private keys; wired into `make check` and `.pre-commit-config.yaml`.
- **Missing**: dependency/vulnerability scan. No pip-audit/osv-scanner/`uv audit` anywhere. `uv` 0.10.6 in this env does NOT expose `uv audit` (verified: unrecognized subcommand); `pip-audit` 2.10.1 runs fine via `uvx` and supports `-r -` (stdin) plus `-r <file>`.
- ADR-0004 mandates "Secret scanning runs locally and in CI" — the scan exists; MP-009's acceptance asks for the pipeline to *detect* a simulated secret and a vulnerable test dependency, i.e. provable detection, not just a passing gate.

### EWMA (MP-025)
- `BaselineKind` StrEnum in `src/marketpulse/baselines/naive.py` has `PERSISTENCE` and `ROLLING_MEAN`. `forecast_baseline(train, test, *, kind, rolling_window=24*7) -> QuantileForecast` computes a center + residual quantiles (P10/P50/P90), `model_version=f"{kind.value}-v1"`.
- `run_walk_forward(rows, *, kind, config)` in `src/marketpulse/backtesting/walk_forward.py` builds expanding folds (`WalkForwardConfig`: min_train=24*30, test=24*7, step=24*7, purge=24, rolling_window=24*7), sorts rows by `prediction_time`, filters training by `target_computed_at <= prediction_time` (leakage-safe), and emits `ForecastEvaluationRow(fold, forecast, actual, target_computed_at)`.
- `C1Pipeline.run_baselines` in `src/marketpulse/pipelines/c1.py` iterates `for kind in BaselineKind` per instrument/target (2 targets × 2 kinds = 4 `BaselineResult` rows today), materializes `evaluations.jsonl`, SVG charts, and the markdown report; CLI `c1-run` writes these under `artifacts/c1`.
- Tests: `tests/backtesting/test_walk_forward.py` parametrizes over `list(BaselineKind)` (auto-includes new kinds) and asserts ordered OOS forecasts; `tests/pipelines/test_c1.py` asserts `len(experiment.results) == 4` and `"persistence" in report` — the count must change when EWMA joins.

## Affected Areas
- `.github/workflows/ci.yml` — unchanged if `make check` absorbs the new scan; only change if a separate job/step is preferred.
- `Makefile` — add `dep-scan` target and include in `check`.
- `scripts/scan-secrets.sh` — add a path argument so tests can point it at a fixture/temp git repo; keep `git grep` (ignores ignored files).
- `scripts/scan-deps.sh` (new) — pip-audit wrapper: `uv export --frozen | uvx pip-audit -r -` (or `uv run pip-audit` if added to dev group); accept a fixture path arg for tests.
- `pyproject.toml` — optionally add `pip-audit` to dev group; must register pytest `integration` marker if used (currently NOT registered; `--strict-markers` would fail).
- `src/marketpulse/baselines/naive.py` — add `EWMA` kind; `_one_step_residuals` handles EWMA; add `ewma_alpha`/span parameter (reuse `rolling_window` as span or add explicit param).
- `src/marketpulse/baselines/__init__.py` — re-export stays the same (kind already exported).
- `src/marketpulse/pipelines/c1.py`, `backtesting/walk_forward.py`, `cli.py`, `reporting/baseline.py` — **no code change required** (enum-driven iteration picks up EWMA); report table may want a model-kind column label tweak only.
- `tests/backtesting/test_walk_forward.py` — parametrization auto-covers EWMA; add EWMA-specific known-value test.
- `tests/pipelines/test_c1.py` — update `results == 4` → `== 6`; optionally assert `"ewma" in report`.
- `tests/` new: `tests/security/test_ci_scans.py` (or similar) — secret scan detection + dependency scan detection with fixtures.
- `docs/adr/0004-secret-management.md` — optionally note dependency scanning added.

## Approaches

### MP-009 — Security scans

1. **Script-based scans wired into `make check` (recommended)**
   - New `scripts/scan-deps.sh`: `uv export --frozen --all-groups | uvx pip-audit -r -` (fail on any vuln); extend `scan-secrets.sh` with a path argument.
   - Add both to `make check`; CI picks it up with zero workflow changes; pre-commit keeps the secret hook.
   - Tests prove detection: temp git repo with planted simulated secret (scan fails), fixture requirements file with a known-vulnerable pin (scan fails).
   - Pros: smallest diff; one quality gate; local + CI parity; provable acceptance criteria.
   - Cons: pip-audit via `uvx` hits network each run unless cached (uvx caches packages); needs a deliberately vulnerable fixture pin (e.g. `django==2.2.0`).
   - Effort: Low

2. **Separate CI job/steps in `ci.yml`**
   - Add `security` job with `gitleaks`/`trufflehog` + `pip-audit` steps, parallel to `quality`.
   - Pros: independent failure signal, faster feedback, purpose-built scanners.
   - Cons: duplicates tooling already half-present (bash scan), more workflow surface, two places to maintain.
   - Effort: Low-Medium

3. **GitHub-native (Dependabot + secret scanning)**
   - Enable repo-level Dependabot alerts and push protection; no YAML for secrets, `dependabot.yml` for updates.
   - Pros: zero maintenance, free for public repos.
   - Cons: not a hard CI gate by itself (alerts ≠ failing pipeline); acceptance says "pipeline detects"; complement, not replacement.
   - Effort: Low

### MP-025 — EWMA

1. **Add `EWMA` to `BaselineKind` + branch in `forecast_baseline` (recommended)**
   - `center = ewma(values, span)` (pandas-style `alpha = 2/(span+1)`; reuse `rolling_window` as span or add `ewma_alpha: float | None`); residuals via one-step EWMA; same quantile machinery.
   - `model_version` becomes `ewma-v1` automatically; walk-forward, pipeline, CLI, report, charts all pick it up with zero signature changes.
   - Tests: known-value EWMA test; update `test_c1` count 4→6.
   - Pros: literally satisfies "misma interfaz y folds que baseline"; ~30 lines; no coupling changes.
   - Cons: EWMA is an econometric model, not strictly a naive baseline — enum naming/docstring reads "C1 models"; acceptable since MP-025's acceptance explicitly asks for baseline interface.
   - Effort: Low

2. **Separate `forecast_ewma` in a new module + registry/dispatch**
   - New `baselines/ewma.py` with its own function; introduce a callable/registry so `run_walk_forward`/`run_baselines` accept any forecaster.
   - Pros: cleaner domain separation, ready for MP-026 GARCH / MP-027 LightGBM which will NOT fit `BaselineKind`.
   - Cons: larger refactor of `walk_forward.py` + `c1.py` + CLI + tests; exceeds the 5h/MP-025 scope; overlaps MP-026/MP-027 work.
   - Effort: Medium

3. **EWMA as its own CLI command / separate artifact**
   - New `c2-run` or `ewma-run` command writing a separate EWMA report.
   - Pros: clean C1/C2 artifact separation; "EWMA run" evidence literal.
   - Cons: duplicate pipeline plumbing now; contradicts "misma interfaz y folds que baseline" (which suggests reusing the existing run); more code.
   - Effort: Medium

## Recommendation
- **MP-009**: Approach 1 — bash scripts + `make check`, plus detection tests. Keeps a single quality gate, minimal CI diff, and satisfies "pipeline detects simulated secret and vulnerable test dependency" with provable tests. Optionally mention GitHub-native scanning as follow-up (MP backlog), not part of this change.
- **MP-025**: Approach 1 — `EWMA` as a third `BaselineKind` with EWMA center + one-step residuals inside `forecast_baseline`, reusing `rolling_window` as span (documented). Zero pipeline changes; auto-included in folds, report, charts, CLI. The registry/dispatch refactor belongs to MP-026/MP-027, not this task.
- Combined change is small and low-risk; both are independent concerns that happen to share a change name for delivery efficiency. Estimate total ~8h (4h + 5h minus overlap) — matches backlog.

## Risks
- **pytest `--strict-markers`**: any `integration`-marked test requires registering the marker in `pyproject.toml`; otherwise suite fails. Prefer unmarked unit tests that run the scripts against fixtures.
- **Network dependence**: pip-audit queries the OSV database; a flaky/no-network CI run fails the scan. Mitigate with `uvx` caching and a pinned vulnerable fixture; accept the dependency in exchange for real vulnerability data.
- **Fixture hygiene**: a planted secret fixture must NOT be committed (would trip the scanner itself); generate the simulated secret at test time or keep the fixture excluded via `.gitignore`/skip path in the scan script.
- **`make check` already includes `compose-config` (needs docker)**: any new CI runs inherit that; not caused by this change.
- **Report count assertions**: `test_pipeline_generates_baseline_report` expects 4 results; EWMA makes 6 — update alongside implementation, not after.
- **Enum semantics**: adding EWMA to `BaselineKind` labels an econometric model as a "baseline"; acceptable per acceptance criteria but document the intent (C2 models reuse baseline interface until registry lands).

## Open Questions
- Should EWMA reuse `rolling_window` as EWMA span (zero new params) or accept an explicit `ewma_alpha`/`span` param with a default? (Recommend: explicit optional `ewma_span` param defaulting to `rolling_window` for clarity, or simply reuse; ask during proposal.)
- Is a `dependabot.yml` + GitHub secret-scanning enablement desired in this change or tracked as a follow-up ticket?
- Should the C1 report rename "C1 baseline report" to something model-agnostic (e.g. "forecast baseline report") once EWMA rows appear? (Cosmetic; decide at proposal.)

## Ready for Proposal
Yes — both items are well-understood, small, and low-risk. Tell the user: MP-009 = extend existing `make check` secret scan with a path arg + add `scan-deps.sh` (pip-audit via uvx) + detection tests; MP-025 = add `EWMA` to `BaselineKind` in `naive.py` with EWMA center/residuals, auto-wired through walk-forward/pipeline/CLI, plus known-value tests and the 4→6 result-count test update.
