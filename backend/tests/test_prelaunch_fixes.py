# -*- coding: utf-8 -*-
"""Pre-launch regression tests on fix/wave-1."""
from pathlib import Path
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_no_legacy_zanjirzan_ir_domain_references():
    """Only zanjirzanhosseini.ir may be referenced; zanjirzan.ir must not appear outside docs/."""
    proc = subprocess.run(
        ["git", "grep", "-n", r"zanjirzan\.ir", "--", ":(exclude)docs/"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 1 and proc.stdout.strip() == "", f"Found legacy zanjirzan.ir references:\n{proc.stdout}"
    from backend.app.core.config import settings

    assert settings.DOMAIN == "zanjirzanhosseini.ir"
    assert settings.SITE_URL.startswith("https://")
    assert "zanjirzanhosseini.ir" in settings.SITE_URL
