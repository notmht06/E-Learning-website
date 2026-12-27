import { MetadataRoute } from 'next';
import { coursesDatabase, scholarlyArticlesDatabase } from '@/lib/data';

export const dynamic = 'force-dynamic';

const BACKEND_BASE = (
  process.env.BACKEND_INTERNAL_URL ||
  (process.env.NEXT_PUBLIC_API_URL ? process.env.NEXT_PUBLIC_API_URL.replace(/\/api\/v1\/?$/, '') : '') ||
  'http://127.0.0.1:8000'
).replace(/\/$/, '');

async function fetchJsonArray(url: string): Promise<any[] | null> {
  try {
    const res = await fetch(url, {
      cache: 'no-store',
      signal: AbortSignal.timeout(4000),
    });
    if (!res.ok) return null;
    const data = await res.json();
    if (Array.isArray(data)) return data;
    if (data && Array.isArray(data.items)) return data.items;
    return null;
  } catch (err) {
    console.warn(`[sitemap] Failed fetching ${url}:`, err);
    return null;
  }
}

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const baseUrl = (process.env.NEXT_PUBLIC_SITE_URL || 'https://zanjirzanhosseini.ir').replace(/\/$/, '');
  const now = new Date();

  const staticRoutes: MetadataRoute.Sitemap = [
    { url: baseUrl, lastModified: now, changeFrequency: 'daily', priority: 1.0 },
    { url: `${baseUrl}/courses`, lastModified: now, changeFrequency: 'daily', priority: 0.95 },
    { url: `${baseUrl}/lectures`, lastModified: now, changeFrequency: 'daily', priority: 0.9 },
    { url: `${baseUrl}/articles`, lastModified: now, changeFrequency: 'weekly', priority: 0.85 },
    { url: `${baseUrl}/roadmap`, lastModified: now, changeFrequency: 'weekly', priority: 0.85 },
    { url: `${baseUrl}/about`, lastModified: now, changeFrequency: 'monthly', priority: 0.7 },
    { url: `${baseUrl}/contact`, lastModified: now, changeFrequency: 'monthly', priority: 0.7 },
    { url: `${baseUrl}/terms`, lastModified: now, changeFrequency: 'monthly', priority: 0.6 },
    { url: `${baseUrl}/search`, lastModified: now, changeFrequency: 'weekly', priority: 0.7 },
  ];

  const [liveCourses, liveArticles] = await Promise.all([
    fetchJsonArray(`${BACKEND_BASE}/api/v1/courses/`),
    fetchJsonArray(`${BACKEND_BASE}/api/v1/admin/public-articles`),
  ]);

  const courseIds = new Set<string>();
  const courseRoutes: MetadataRoute.Sitemap = [];
  if (liveCourses) {
    for (const c of liveCourses) {
      const id = String(c?.id || '').trim();
      if (!id || courseIds.has(id)) continue;
      courseIds.add(id);
      courseRoutes.push({
        url: `${baseUrl}/courses/${encodeURIComponent(id)}`,
        lastModified: c?.updated_at ? new Date(c.updated_at) : now,
        changeFrequency: 'weekly',
        priority: 0.85,
      });
    }
  } else {
    for (const id of Object.keys(coursesDatabase)) {
      courseRoutes.push({
        url: `${baseUrl}/courses/${id}`,
        lastModified: now,
        changeFrequency: 'weekly',
        priority: 0.85,
      });
    }
  }

  const articleSlugs = new Set<string>();
  const articleRoutes: MetadataRoute.Sitemap = [];
  if (liveArticles) {
    for (const a of liveArticles) {
      const slug = String(a?.slug || a?.id || '').trim();
      if (!slug || articleSlugs.has(slug)) continue;
      articleSlugs.add(slug);
      articleRoutes.push({
        url: `${baseUrl}/articles/${encodeURIComponent(slug)}`,
        lastModified: a?.updated_at ? new Date(a.updated_at) : now,
        changeFrequency: 'monthly',
        priority: 0.8,
      });
    }
  } else {
    for (const article of scholarlyArticlesDatabase) {
      articleRoutes.push({
        url: `${baseUrl}/articles/${article.slug}`,
        lastModified: now,
        changeFrequency: 'monthly',
        priority: 0.8,
      });
    }
  }

  return [...staticRoutes, ...courseRoutes, ...articleRoutes];
}
