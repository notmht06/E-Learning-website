import DOMPurify from 'isomorphic-dompurify';

/**
 * DOMPurify-backed HTML sanitizer for CMS rich-text content rendered via dangerouslySetInnerHTML.
 * Safe to invoke during both Next.js SSR and client hydration.
 */
export function sanitizeHtml(input: string | null | undefined): string {
  if (!input) return '';
  return DOMPurify.sanitize(String(input), {
    ALLOWED_TAGS: [
      'p', 'br', 'strong', 'b', 'em', 'i', 'u', 's', 'mark',
      'h1', 'h2', 'h3', 'h4', 'ul', 'ol', 'li', 'blockquote',
      'a', 'img', 'figure', 'figcaption', 'hr',
      'table', 'thead', 'tbody', 'tr', 'th', 'td',
      'div', 'span', 'audio', 'video', 'source',
    ],
    ALLOWED_ATTR: [
      'href', 'src', 'alt', 'title', 'class', 'dir', 'target', 'rel',
      'download', 'controls',
    ],
    ALLOW_DATA_ATTR: false,
    ALLOWED_URI_REGEXP: /^(?:(?:https?|mailto):|\/[^/])/i,
  });
}

export function isSafeLinkUrl(rawUrl: string): boolean {
  const trimmed = String(rawUrl || '').trim();
  if (!trimmed) return false;
  return /^(?:(?:https?|mailto):|\/[^/])/i.test(trimmed);
}
