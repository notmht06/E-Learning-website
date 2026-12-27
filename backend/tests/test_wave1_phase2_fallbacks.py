# -*- coding: utf-8 -*-
"""Wave 1 Phase 2 regression check: no hardcoded fake fallbacks in countdown/notes cards."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_no_hardcoded_live_countdown_or_notes_fallback():
    countdown = (
        ROOT / "frontend/src/components/dashboard/shared/LiveClassCountdownCard.tsx"
    ).read_text(encoding="utf-8")
    assert "course-falsafe-asfar-1" not in countdown
    assert "دوره خارج شرح اسفار اربعه ملاصدرا" not in countdown
    assert "if (!nextCourse)" in countdown

    notes = (
        ROOT / "frontend/src/components/dashboard/tabs/DashboardNotesTab.tsx"
    ).read_text(encoding="utf-8")
    assert "getInitialNotes" not in notes
    assert "useState<LocalNoteItem[]>([])" in notes
