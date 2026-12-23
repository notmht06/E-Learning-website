# -*- coding: utf-8 -*-
"""
Automated Persian Dictionary Integrity & Writing Standards Compliance Test
پایگاه رسمی و جامع علمی و پژوهشی حجت الاسلام دکتر زنجیرزن حسینی
"""

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT_DIR = Path(__file__).resolve().parent.parent.parent


def test_i18n_parity_and_compliance():
    locales_dir = ROOT_DIR / "frontend/src/locales"
    assert locales_dir.exists(), "locales directory missing!"

    fa_text = (locales_dir / "fa.ts").read_text(encoding="utf-8")
    index_text = (locales_dir / "index.ts").read_text(encoding="utf-8")

    keys = []
    for line in fa_text.splitlines():
        line = line.strip()
        if (
            not line
            or line.startswith("//")
            or line.startswith("export")
            or line.startswith("import")
            or line in ["} as const;", "};"]
        ):
            continue
        m = re.match(r"^([a-zA-Z0-9_]+)\s*:", line)
        if m:
            keys.append(m.group(1))

    assert len(keys) > 100, f"Unexpectedly few keys in fa.ts: {len(keys)}"
    assert len(keys) == len(set(keys)), "Duplicate translation keys found in fa.ts!"

    # Ensure unused ar/en bundles are not imported into production client JS
    assert "from './ar'" not in index_text and 'from "./ar"' not in index_text, "ar.ts should not be bundled!"
    assert "from './en'" not in index_text and 'from "./en"' not in index_text, "en.ts should not be bundled!"

    # Scholar identity check
    assert "حجت الاسلام دکتر زنجیرزن حسینی" in fa_text, "Official Scholar name missing in fa.ts"

    # Anti-slop Persian writing checks
    forbidden = ["می‌باشد", "می باشد", "می‌باشند", "می باشند", "لازم به ذکر است", "شایان ذکر است"]
    for phrase in forbidden:
        assert phrase not in fa_text, f"Forbidden Persian phrase found: {phrase}"

    # Verify data.ts backwards compatibility re-export
    data_text = (ROOT_DIR / "frontend/src/lib/data.ts").read_text(encoding="utf-8")
    assert "export { i18nDict, type SupportedLang } from '@/locales';" in data_text, "Re-export in data.ts missing!"

    print(f"Persian-only dictionary compliance PASSED ({len(keys)} unique keys).")
    return True


if __name__ == "__main__":
    test_i18n_parity_and_compliance()
