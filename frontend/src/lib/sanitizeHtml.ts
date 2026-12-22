/**
 * Zero-dependency HTML sanitizer for CMS rich-text content rendered via dangerouslySetInnerHTML.
 * Strips executable tags, inline event handlers, style expressions, and unsafe URL schemes.
 * Safe to invoke during both Next.js SSR and client hydration.
 */
const FORBIDDEN_TAGS = /<(script|style|iframe|object|embed|form|input|button|textarea|select|meta|link|base|svg|math)[^>]*>[\s\S]*?<\/\1>|<(script|style|iframe|object|embed|form|input|button|textarea|select|meta|link|base|svg|math)[^>]*\/?>/gi;

const EVENT_HANDLER_ATTR = /\s+on[a-z0-9_-]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi;
const JS_OR_DATA_HREF = /\s+(href|src|xlink:href|action|formaction)\s*=\s*(?:"\s*(?:javascript|vbscript|data)\s*:[^"]*"|'\s*(?:javascript|vbscript|data)\s*:[^']*'|\s*(?:javascript|vbscript|data)\s*:[^\s>]+)/gi;
const SRCDOC_ATTR = /\s+srcdoc\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi;
const STYLE_EXPR = /\s+style\s*=\s*(?:"[^"]*(?:expression|url\s*\(\s*['"]?\s*javascript:)[^"]*"|'[^']*(?:expression|url\s*\(\s*['"]?\s*javascript:)[^']*')/gi;

export function sanitizeHtml(input: string | null | undefined): string {
  if (!input) return '';
  let out = String(input);
  // Repeat tag stripping until stable to neutralize nested tag obfuscation (e.g. <scr<script>ipt>)
  for (let i = 0; i < 3; i++) {
    const next = out.replace(FORBIDDEN_TAGS, '');
    if (next === out) break;
    out = next;
  }
  out = out
    .replace(EVENT_HANDLER_ATTR, '')
    .replace(JS_OR_DATA_HREF, '')
    .replace(SRCDOC_ATTR, '')
    .replace(STYLE_EXPR, '');
  return out;
}
