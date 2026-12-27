# -*- coding: utf-8 -*-
"""Wave 1 S-10 regression test: ensure contenteditable is removed, innerHTML writes are sanitized, and createLink checks schemes."""
import subprocess
from pathlib import Path


def test_s10_sanitize_html_and_editors():
    root = Path(__file__).resolve().parents[2]
    san = (root / "frontend" / "src" / "lib" / "sanitizeHtml.ts").read_text(encoding="utf-8")
    cms = (root / "frontend" / "src" / "components" / "admin" / "RichTextCmsEditor.tsx").read_text(encoding="utf-8")
    rte = (root / "frontend" / "src" / "components" / "ui" / "RichTextEditor.tsx").read_text(encoding="utf-8")

    assert "contenteditable" not in san
    assert "isSafeLinkUrl" in san

    for name, src in (("RichTextCmsEditor", cms), ("RichTextEditor", rte)):
        assert "isSafeLinkUrl(" in src, f"{name} must guard createLink with isSafeLinkUrl"
        assert "const incoming = sanitizeHtml(" in src, f"{name} must sanitize incoming HTML"
        assert "div.innerHTML = htmlSnippet;" not in src, f"{name} assigns raw htmlSnippet"
        assert "el.innerHTML += htmlSnippet;" not in src, f"{name} appends raw htmlSnippet"

    js = r"""
const re = /^(?:(?:https?|mailto):|\/[^/])/i;
for (const bad of ['javascript:alert(1)', 'JAVASCRIPT:foo', 'data:text/html,<script>', '//evil.com', 'vbscript:msg']) {
  if (re.test(bad.trim())) throw new Error('Should reject: ' + bad);
}
for (const good of ['https://example.com', 'http://example.com/a', 'mailto:a@b.ir', '/courses/1']) {
  if (!re.test(good.trim())) throw new Error('Should allow: ' + good);
}
"""
    subprocess.run(["node", "-e", js], check=True)
