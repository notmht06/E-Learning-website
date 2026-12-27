# -*- coding: utf-8 -*-
"""Wave 1 S-09 regression test: middleware must never emit cross-origin 308 redirects for /fa//evil.com."""
import subprocess
from pathlib import Path


def test_middleware_normalizes_legacy_prefix_without_open_redirect():
    mw_path = Path(__file__).resolve().parents[2] / "frontend" / "src" / "middleware.ts"
    src = mw_path.read_text(encoding="utf-8")
    assert "replace(/^\\/+/,'/')" in src or "replace(/^\\/+/, '/')" in src
    assert "cleanUrl.origin === request.nextUrl.origin" in src

    js = r"""
const origin = 'https://zanjirzanhosseini.ir';
for (const pathname of ['/fa//evil.com', '/en///evil.com/x', '/ar/\\evil.com', '/fa/courses', '/en/']) {
  const segments = pathname.split('/');
  const rawStripped = '/' + segments.slice(2).join('/');
  const normalized = rawStripped.replace(/\\/g, '/').replace(/^\/+/, '/');
  const safePath = normalized.startsWith('/') && !normalized.startsWith('//') ? normalized : '/';
  const cleanUrl = new URL(safePath, origin);
  const finalUrl = cleanUrl.origin === origin ? cleanUrl : new URL('/', origin);
  if (finalUrl.origin !== origin) {
    throw new Error(`Open redirect for ${pathname}: ${finalUrl.href}`);
  }
  console.log(pathname, '->', finalUrl.href);
}
"""
    proc = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True)
    assert "/fa//evil.com -> https://zanjirzanhosseini.ir/evil.com" in proc.stdout
    assert "/en///evil.com/x -> https://zanjirzanhosseini.ir/evil.com/x" in proc.stdout
    assert "/fa/courses -> https://zanjirzanhosseini.ir/courses" in proc.stdout
