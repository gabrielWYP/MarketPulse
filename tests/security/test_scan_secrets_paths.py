import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "tests" / "fixtures"
MISSING_PATH = REPO_ROOT / "tests" / "fixtures" / "does-not-exist"


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["./scripts/scan-secrets.sh", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_scan_secrets_fails_on_missing_path() -> None:
    result = _run(str(MISSING_PATH.relative_to(REPO_ROOT)))
    assert result.returncode == 1
    assert '"status":"failed"' in result.stderr


def test_scan_secrets_fails_on_path_outside_repository(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("token=ghp_" + "B" * 36 + "\n", encoding="utf-8")
    result = _run(str(secret))
    assert result.returncode == 1
    assert '"status":"failed"' in result.stderr


def test_scan_secrets_path_mode_only_scans_given_path() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    secret = FIXTURES / "secret.txt"
    secret.write_text("token=ghp_" + "C" * 36 + "\n", encoding="utf-8")
    try:
        outside = _run("src")
        inside = _run("tests/fixtures")
    finally:
        secret.unlink(missing_ok=True)
        if FIXTURES.exists() and not any(FIXTURES.iterdir()):
            FIXTURES.rmdir()
    assert outside.returncode == 0
    assert inside.returncode == 1
    assert "tests/fixtures/secret.txt" in inside.stdout
