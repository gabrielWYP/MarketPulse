import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "tests" / "fixtures"


def _run_secret_scan(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["./scripts/scan-secrets.sh", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def _write_secret_fixture() -> Path:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    secret_file = FIXTURES / "secret.txt"
    token = "ghp_" + "A" * 36
    secret_file.write_text(f"token={token}\n", encoding="utf-8")
    return secret_file


def _remove_fixture(secret_file: Path) -> None:
    secret_file.unlink(missing_ok=True)
    if FIXTURES.exists() and not any(FIXTURES.iterdir()):
        FIXTURES.rmdir()


def test_scan_secrets_detects_simulated_secret_in_path() -> None:
    secret_file = _write_secret_fixture()
    try:
        result = _run_secret_scan("tests/fixtures")
    finally:
        _remove_fixture(secret_file)

    assert result.returncode == 1
    assert "tests/fixtures/secret.txt" in result.stdout
    assert '"status":"failed"' in result.stderr


def test_scan_secrets_without_path_ignores_untracked_fixture() -> None:
    secret_file = _write_secret_fixture()
    try:
        result = _run_secret_scan()
    finally:
        _remove_fixture(secret_file)

    assert result.returncode == 0
    assert '"status":"passed"' in result.stdout
