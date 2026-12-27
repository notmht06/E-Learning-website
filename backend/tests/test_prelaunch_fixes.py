# -*- coding: utf-8 -*-
"""Pre-launch regression tests on fix/wave-1."""
from pathlib import Path
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_no_legacy_zanjirzan_ir_domain_references():
    """Only zanjirzanhosseini.ir may be referenced; zanjirzan.ir must not appear outside docs/."""
    proc = subprocess.run(
        ["git", "grep", "-n", r"zanjirzan\.ir", "--", ":(exclude)docs/", ":(exclude)backend/tests/test_prelaunch_fixes.py"],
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


def test_checkout_skips_postal_and_address_for_digital_orders():
    """Checkout must require postal code and street address only when a physical book is in the cart."""
    code = (REPO_ROOT / "frontend/src/app/checkout/page.tsx").read_text(encoding="utf-8")
    assert "hasPhysicalItem" in code
    assert "if (hasPhysicalItem)" in code
    assert "postal_code: hasPhysicalItem ?" in code
    assert "shipping_address: hasPhysicalItem" in code
    assert "item.itemType === 'book_print'" in code

