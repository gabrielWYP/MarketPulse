# Security scans

## Requirements

| ID | Requirement |
|---|---|
| SEC-1 | `scripts/scan-deps.sh` MUST audit locked dependencies with `uv export --frozen --all-groups --no-emit-project | uvx pip-audit -r /dev/stdin` and exit non-zero on vulnerabilities or audit errors. |
| SEC-2 | `scripts/scan-secrets.sh <path>` MUST scan only `<path>` while keeping the `git grep` pattern; invocation without `<path>` MUST keep `git grep` over tracked files. A missing or out-of-repository path MUST fail explicitly (exit non-zero, failed log). |
| SEC-3 | `make check` MUST run `secret-scan` and `dep-scan` before `compose-config`. |
| SEC-4 | `tests/security/` MUST prove detection: one test fails `scan-deps.sh` on a vulnerable fixture, another fails `scan-secrets.sh` on a simulated secret. |

## Scenarios

- **Clean run**: GIVEN no vulnerable packages; WHEN `make check` runs; THEN `scan-deps.sh` exits 0 and logs passed.
- **Vulnerable fixture**: GIVEN a requirements file with `django==2.2.0`; WHEN `scan-deps.sh` reads it; THEN it exits 1 and logs failed.
- **Path scan**: GIVEN `tests/fixtures/secret.txt` with `ghp_...`; WHEN `./scripts/scan-secrets.sh tests/fixtures` runs; THEN it exits 1 listing the match.

## Interfaces

- `scan-deps.sh [requirements-file]`: optional requirements file; default pipes the locked export; stdout `{"event":"dep_scan","status":"passed"}`, failures print `{"event":"dep_scan","status":"failed"}` to stderr and exit 1.
- `scan-secrets.sh [path]`: optional path (`git grep --untracked --no-exclude-standard`); no-arg mode keeps the tracked-file scan; exits 1 on match. Invalid or out-of-repository paths also exit 1 with the failed log. Exits 1 on match.
- `Makefile`: `dep-scan` target; `check` depends on `secret-scan` and `dep-scan`.

## Errors

- Missing `uvx` or network failure: non-zero exit, CI fails.
- Fixture leakage risk: secret fixtures are generated at test time; `tests/fixtures/` is gitignored.

## Tests

- `tests/security/test_scan_deps.py`: assert vulnerable fixture fails.
- `tests/security/test_scan_secrets.py`: assert simulated secret is detected; no-arg mode ignores untracked fixtures.
- `tests/security/test_scan_secrets_paths.py`: missing/out-of-repository paths fail; path mode scans only the given path.
