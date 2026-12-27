import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "tests" / "fixtures"


def test_scan_deps_fails_on_vulnerable_fixture() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    requirements = FIXTURES / "requirements-vulnerable.txt"
    requirements.write_text("django==2.2.0\n", encoding="utf-8")
    try:
        result = subprocess.run(
            ["./scripts/scan-deps.sh", str(requirements.relative_to(REPO_ROOT))],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        requirements.unlink(missing_ok=True)
        if FIXTURES.exists() and not any(FIXTURES.iterdir()):
            FIXTURES.rmdir()

    assert result.returncode == 1
    assert "django" in result.stdout
    assert '"status":"failed"' in result.stderr
