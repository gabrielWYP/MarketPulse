# Proposal: MP-009 + MP-025 — Security scans in CI and EWMA baseline

> Backlog tickets: [MP-009](../../../../docs/planning/backlog.md) (C0, Security, In Progress), [MP-025](../../../../docs/planning/backlog.md) (C2, Econometric Models, Not Started).
> Exploration: `exploration.md`. All three exploration open questions were pre-resolved by the orchestrator scope decisions (report rename, minimal MP-009, explicit `ewma_span`).

## Intent

Close the C0 security gap: the CI pipeline MUST provably detect a simulated secret and a planted vulnerable dependency — not merely pass a gate. Start C2 with a reproducible EWMA baseline that reuses the existing baseline interface and walk-forward folds, so the first econometric model has a comparable baseline before GARCH/LightGBM.

## Scope

### In Scope

- **MP-009**
  - New `scripts/scan-deps.sh`: `uv export --frozen --all-groups | uvx pip-audit -r -` (fail on any vuln).
  - Extend `scripts/scan-secrets.sh` with a path argument (keep `git grep`; ignore ignored files).
  - Wire both into `make check`; CI picks them up via `make check` with zero workflow edits.
  - Detection tests: planted simulated secret + pinned vulnerable fixture dependency → scans fail.
- **MP-025**
  - Add `EWMA` to `BaselineKind` in `src/marketpulse/baselines/naive.py`; EWMA center + one-step residuals via `_one_step_residuals`.
  - Add explicit `ewma_span: int | None` param to `forecast_baseline`; `None` ⇒ reuse `rolling_window`.
  - `model_version = "ewma-v1"` auto-derived; walk-forward, pipeline, CLI, charts pick up via enum iteration.
  - Rename the C1 report title from "C1 baseline report" to "forecast baseline report".
  - Tests: EWMA known-value test; update `test_c1` result count 4→6; assert `"ewma"` and new title in report.

### Out of Scope

- Forecaster registry/dispatch refactor (deferred to MP-026 GARCH / MP-027 LightGBM).
- GitHub-native Dependabot / secret-scanning config.
- Dependency updates beyond scan wiring.
- GARCH, LightGBM, Optuna, MLflow tracking.

## Capabilities

> `openspec/specs/` is empty — existing baseline/walk-forward/report behavior is captured for the first time here, so all capabilities are new.

### New Capabilities

- `security-scans`: CI secret + dependency vulnerability scanning scripted into `make check`, with provable detection tests.
- `ewma-forecast-baseline`: EWMA as a third `BaselineKind` reusing the baseline interface and walk-forward folds; explicit `ewma_span` parameter.
- `forecast-baseline-report`: model-agnostic baseline report naming (was "C1 baseline report"), so EWMA rows fit without implying a C1 baseline.

### Modified Capabilities

- None. No main specs exist yet; existing baseline behavior is first-captured under the new capabilities above.

## Approach

Per exploration recommendation: MP-009 Approach 1 (bash scripts into `make check` + detection tests) and MP-025 Approach 1 (`EWMA` as a new `BaselineKind`, enum-driven iteration, no pipeline signature changes). Two small, low-risk, independent concerns sharing one change for delivery efficiency. Combined ~8h.

## Affected Areas

| Area | Impact | Description |
|------|--------|-------------|
| `scripts/scan-deps.sh` | New | pip-audit wrapper via `uvx` |
| `scripts/scan-secrets.sh` | Modified | add path argument for fixture targeting |
| `Makefile` | Modified | add `dep-scan` target; include in `check` |
| `src/marketpulse/baselines/naive.py` | Modified | add `EWMA` kind + `ewma_span` param |
| `src/marketpulse/reporting/baseline.py` | Modified | rename report title |
| `tests/security/*`, `tests/baselines/*`, `tests/pipelines/test_c1.py` | New/Modified | detection + EWMA known-value + count tests |

## Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| pip-audit network/OSV flakiness in CI | Med | `uvx` caching; pinned vulnerable fixture; document the tradeoff |
| Planted secret fixture trips the real scanner | Low | generate fixture at test time; exclude via `.gitignore`/scan skip path |
| `--strict-markers` on a new marker | Low | use unmarked unit tests against fixtures |
| EWMA labeled a "baseline" (C2 econometric) | Low | document intent; registry refactor lands in MP-026/MP-027 |
| `test_c1` count assertion 4→6 mismatch | Low | update alongside implementation, not after |

## Rollback Plan

Remove `dep-scan` from `make check`; delete `scripts/scan-deps.sh`; revert `scan-secrets.sh` path arg. Remove `EWMA` from `BaselineKind` and the `ewma_span` param. Revert the report title. Drop new tests. Enum-driven iteration means no walk-forward/pipeline/CLI code revert is required beyond `naive.py`.

## Dependencies

- `uvx` available in CI (uv 0.10.6 confirmed; `uv audit` is NOT available — pip-audit via `uvx` is the chosen path).
- A known-vulnerable pinned fixture (e.g. `django==2.2.0`) for the dependency-detection test.

## Success Criteria

- [ ] `make check` fails when a simulated secret or a vulnerable fixture dependency is present.
- [ ] `uv run pytest tests/security/` proves both scans detect their target.
- [ ] `EWMA` runs through the same walk-forward folds and interface as persistence/rolling-mean.
- [ ] `test_c1` asserts 6 baseline results and `"ewma"` + "forecast baseline report" in the generated report.
- [ ] `make check` and `uv run pytest` pass green with coverage ≥ 90.