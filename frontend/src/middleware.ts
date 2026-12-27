import { NextRequest, NextResponse } from 'next/server';

const LEGACY_LOCALE_PREFIXES = new Set(['fa', 'en', 'ar']);

export function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  if (
    pathname.startsWith('/_next') ||
    pathname.startsWith('/api') ||
    pathname.startsWith('/stream') ||
    pathname.startsWith('/static') ||
    pathname.startsWith('/images') ||
    pathname.startsWith('/fonts') ||
    pathname.startsWith('/audio') ||
    pathname.startsWith('/videos') ||
    pathname.startsWith('/sample-books') ||
    /\.(?:png|jpg|jpeg|gif|webp|svg|ico|css|js|woff|woff2|ttf|eot|mp3|mp4|m4a|vtt|pdf|json|txt|xml|map)$/i.test(pathname)
  ) {
    return NextResponse.next();
  }

  // Redirect any legacy /en, /ar, or /fa prefixed paths cleanly to canonical Persian URLs
  const segments = pathname.split('/');
  if (LEGACY_LOCALE_PREFIXES.has(segments[1])) {
    const rawStripped = '/' + segments.slice(2).join('/');
    const normalized = rawStripped.replace(/\\/g, '/').replace(/^\/+/, '/');
    const safePath = normalized.startsWith('/') && !normalized.startsWith('//') ? normalized : '/';
    const cleanUrl = new URL(safePath, request.nextUrl.origin);
    cleanUrl.search = search;
    const finalUrl = cleanUrl.origin === request.nextUrl.origin ? cleanUrl : new URL('/', request.nextUrl.origin);
    const redirectResponse = NextResponse.redirect(finalUrl, 308);
    redirectResponse.headers.set('x-zan-locale', 'fa');
    redirectResponse.headers.set('x-zan-lang', 'fa');
    return redirectResponse;
  }

  const response = NextResponse.next();
  response.headers.set('x-zan-locale', 'fa');
  response.headers.set('x-zan-lang', 'fa');
  return response;
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico).*)'],
};
