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


def test_no_default_20_hour_course_duration(client, admin_token):
    """Creating a course without specifying duration must leave hours empty and total_duration_hours=0."""
    import uuid

    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    cid = f"course-nodur-{uuid.uuid4().hex[:6]}"
    res = client.post(
        "/api/v1/admin/courses/create",
        json={
            "id": cid,
            "title": "دوره بدون مدت پیش‌فرض",
            "category": "فلسفه",
            "level": "مقدماتی",
            "price": "رایگان",
            "price_tomans": 0,
            "type": "offline",
            "content_kind": "studio_course",
        },
        headers=adm_hdr,
    )
    assert res.status_code in (200, 201), res.text
    course = res.json()["course"]
    assert course.get("hours") == ""
    assert course.get("total_duration_hours", 0) == 0

    for rel in (
        "backend/app/schemas/admin.py",
        "backend/app/services/admin_service.py",
        "frontend/src/components/admin/tabs/AdminCoursesTab.tsx",
        "frontend/src/context/DataContext.tsx",
    ):
        assert "۲۰ ساعت" not in (REPO_ROOT / rel).read_text(encoding="utf-8"), f"Found fake 20h default in {rel}"


