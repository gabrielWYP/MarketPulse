# Design: MP-009 + MP-025 — Security scans in CI and EWMA baseline

## Technical Approach

Two independent concerns, one change. MP-009: bash scan scripts in `make check`, proven by subprocess detection tests with runtime-generated fixtures. MP-025: `EWMA` as a third `BaselineKind` with a dependency-free recursion; walk-forward/pipeline/CLI/charts pick it up via existing enum iteration (`for kind in BaselineKind` in `c1.py`). Report title renamed so EWMA rows don't imply a C1-only report. Covers `security-scans`, `ewma-forecast-baseline`, `forecast-baseline-report`.

## Architecture Decisions

| Decision | Alternatives (tradeoff) | Choice | Rationale |
|---|---|---|---|
| Dep audit runner | `uv audit` — absent in uv 0.10.6 | `uvx pip-audit`, unpinned | Only working path; flakiness accepted, uvx-cached |
| Dep-scan stdin | `-r -` — rejected by pip-audit 2.10.1 (`invalid requirements input: -`) | `--no-emit-project` + `-r /dev/stdin` | Editable `-e .` breaks pip-audit's hashed install; project has no published package to audit |
| Vulnerable locked deps | leave gate red / ignore vulns | minimal lock upgrade (`certifi`, `filelock`, `urllib3`, `virtualenv`; `pytest` constraint `>=9.0.3,<10`) | New gate must pass on the repo; pytest 8.4.2 has no fixed 8.x |
| Dep-scan test input | always `uv export` (unpinnable) | optional `[requirements-file]` arg; default pipe per SEC-1 | Hermetic `django==2.2.0` fixture; production path untouched |
| Secret path mode | `grep -r` (breaks "keep git grep") | `git grep --untracked --no-exclude-standard` | Runtime fixtures are untracked AND gitignored; plain `git grep` misses them. No-arg mode byte-identical (SEC-2) |
| EWMA formula | pandas `ewm` (heavy dep) | manual `alpha=2/(span+1)`, `e_t=alpha*x_t+(1-alpha)*e_{t-1}`, `e_0=x_0` | Equals pandas `adjust=False`; zero deps; O(n) |
| Residual span | recompute from `len(values)` (wrong) | `_one_step_residuals(values, kind, *, ewma_span=None)` | Span must flow in — documented deviation from spec's 2-arg sketch; backward-compatible |
| Registry/dispatch | build now | enum iteration only | Deferred to MP-026/MP-027 per proposal |

## Data Flow

MP-009:

    make check ─→ secret-scan ─→ scan-secrets.sh [path] ─git grep─→ exit 0/1 + JSON log
              └─→ dep-scan ─→ uv export --frozen --all-groups --no-emit-project | uvx pip-audit -r /dev/stdin ─→ exit 0/1 + JSON log
    tests/security ─subprocess(cwd=repo root)─→ scripts ← fixture tests/fixtures/ (gitignored, torn down)

MP-025:

    run_baselines ─for kind in BaselineKind─→ run_walk_forward(kind, rolling_window)
      └─→ forecast_baseline(kind=EWMA)          # ewma_span=None ⇒ span=rolling_window
            span = ewma_span or rolling_window
            center = _ewma_center(values, span)
            residuals = _one_step_residuals(values, EWMA, ewma_span=span)
            └─→ QuantileForecast(model_version="ewma-v1")   # f"{kind.value}-v1" (EWMA-4)
      └─→ render_baseline_report(6 results) ─→ "# forecast baseline report"

## File Changes

| File | Action | Description |
|------|--------|-------------|
| `scripts/scan-deps.sh` | Create | pip-audit wrapper; optional file arg; JSON log contract |
| `scripts/scan-secrets.sh` | Modify | optional path arg; no-arg unchanged |
| `Makefile` | Modify | `dep-scan` target; `check: lint format-check typecheck test secret-scan dep-scan compose-config` (SEC-3) |
| `.gitignore` | Modify | add `tests/fixtures/` |
| `src/marketpulse/baselines/naive.py` | Modify | `EWMA`, `ewma_span`, `_ewma_center`, residuals branch |
| `src/marketpulse/reporting/baseline.py` | Modify | title → `# forecast baseline report` (RPT-1) |
| `tests/security/test_scan_{deps,secrets}.py` | Create | subprocess detection; runtime fixtures; unmarked (`--strict-markers` safe) |
| `tests/baselines/test_naive.py` | Create | EWMA unit tests (new dir, no `__init__.py` per convention) |
| `tests/pipelines/test_c1.py` | Modify | 4→6 results; assert `"ewma"` + new title |
| `pyproject.toml` | Modify | dev constraint `pytest>=9.0.3,<10` (fixed version for PYSEC-2026-1845) |
| `uv.lock` | Modify | lock upgrade of deps flagged by the new dep-scan |

`.pre-commit-config.yaml`: unchanged — pip-audit via `uvx` is not a project dep; dep-scan is network-bound, stays in `make check`, not pre-commit. The new dep-scan gate flagged 69 vulnerabilities in 5 locked packages; minimal upgrades keep `make check` green and the gate becomes the enforcement point for vulnerable locked dependencies.

## Interfaces / Contracts

```python
class BaselineKind(StrEnum):
    PERSISTENCE = "persistence"
    ROLLING_MEAN = "rolling_mean"
    EWMA = "ewma"


def forecast_baseline(
    train: Sequence[TrainingRow],
    test: TrainingRow,
    *,
    kind: BaselineKind,
    rolling_window: int = 24 * 7,
    ewma_span: int | None = None,  # None ⇒ rolling_window; <2 ⇒ ValueError
) -> QuantileForecast: ...


def _ewma_center(values: Sequence[float], span: int) -> float: ...
def _one_step_residuals(
    values: Sequence[float], kind: BaselineKind, *, ewma_span: int | None = None
) -> list[float]: ...  # EWMA: pred[i] = _ewma_center(values[:i], span)
```

Scripts emit `{"event":"dep_scan"|"secret_scan","status":"passed"}` on stdout; failures go to stderr with exit 1, matches listed on stdout.

## Testing Strategy

Strict TDD — every RED test fails before any production change:

| # | Layer | RED test | Asserts |
|---|---|---|---|
| 1 | unit (subprocess) | `test_scan_secrets.py` | path mode exits 1 listing runtime `ghp_...` fixture; no-arg exits 0 with fixture present |
| 2 | unit (subprocess) | `test_scan_deps.py` | `django==2.2.0` fixture ⇒ exit 1 + failed log (network-dependent — documented) |
| 3 | unit | `test_naive.py` | `EWMA == "ewma"`; span=None+window=7 ⇒ span 7; known value `[1,2,3,4,5]` span 3 ⇒ alpha 0.5, center 4.0625, residuals `[1,1.5,1.75,1.875]` ⇒ P10≈5.2125, P50≈5.6875, P90≈5.9; `ewma_span=1` ⇒ ValueError; persistence/rolling-mean unchanged (BASE-1) |
| 4 | integration | `test_c1.py` | 6 results; `"ewma"` + `"forecast baseline report"` in markdown |

GREEN mirrors the same order. Tests 3–4 hit every new Python branch (span None/explicit/<2, EWMA residuals), preserving the 90% branch gate. Bash scripts sit outside coverage; CI exercises them via `make check`.

## Threat Matrix

| Boundary | Applicability | Design response | Planned RED tests |
|---|---|---|---|
| Documentation-like paths | N/A — no doc-like file classification/execution; fixture is inert pip-audit input | — | — |
| Git repository selection | Applicable — path-mode `git grep` + subprocess tests | tests run with `cwd`=repo root; path passed via `--` pathspec; no-arg mode unchanged | path-mode detection; no-arg-ignores-fixture |
| Commit / Push / PR commands | N/A — no index, push, or PR automation | — | — |

## Migration / Rollout

No migration. Rollback per proposal: drop `dep-scan` from `check`, delete `scan-deps.sh`, revert path arg, remove `EWMA`/`ewma_span`, revert title, drop tests. Enum iteration means no other revert.

## Open Questions

- None blocking. (Follow-up option: pin pip-audit version if CI flakiness appears.)
