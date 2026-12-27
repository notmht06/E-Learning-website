import React from 'react';
import { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { scholarlyArticlesDatabase } from '@/lib/data';
import { ArticleDetailClient } from './ArticleDetailClient';
import { serializeJsonLd } from '@/lib/jsonLd';

interface Props {
  params: Promise<{ slug: string }>;
}

export const dynamic = 'force-dynamic';

const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL || 'https://zanjirzan.ir').replace(/\/$/, '');
const BACKEND_BASE = (
  process.env.BACKEND_INTERNAL_URL ||
  (process.env.NEXT_PUBLIC_API_URL ? process.env.NEXT_PUBLIC_API_URL.replace(/\/api\/v1\/?$/, '') : '') ||
  'http://127.0.0.1:8000'
).replace(/\/$/, '');

async function resolveArticleForSsr(slug: string) {
  try {
    const res = await fetch(`${BACKEND_BASE}/api/v1/admin/public-articles`, {
      cache: 'no-store',
      signal: AbortSignal.timeout(4000),
    });
    if (res.ok) {
      const list = await res.json();
      if (Array.isArray(list)) {
        const found = list.find((a: any) => a && (a.slug === slug || a.id === slug));
        if (found) {
          return {
            id: String(found.id || slug),
            slug: String(found.slug || found.id || slug),
            title_fa: String(found.title_fa || found.title || ''),
            title: String(found.title || found.title_fa || ''),
            abstract_fa: String(found.abstract_fa || found.abstract || ''),
            abstract: String(found.abstract || found.abstract_fa || ''),
            publishDate_en: String(found.publishDate_en || found.publishDate || found.created_at || ''),
            publishDate: String(found.publishDate || found.created_at || ''),
          };
        }
      }
    }
  } catch {
    // Fallback to static articles if backend is unreachable
  }
  return scholarlyArticlesDatabase.find((a) => a.slug === slug || a.id === slug) || null;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const article = await resolveArticleForSsr(slug);

  if (!article) {
    return {
      title: 'صفحه یا اثر مورد نظر یافت نشد | حجت الاسلام دکتر زنجیرزن حسینی',
      robots: { index: false, follow: false },
    };
  }

  const title = `${article.title_fa || article.title} | حجت الاسلام دکتر زنجیرزن حسینی`;
  const description =
    article.abstract_fa ||
    article.abstract ||
    'مقالات و جستارهای برهانی پایگاه رسمی حیات (حجت الاسلام دکتر زنجیرزن حسینی)';
  const url = `${SITE_URL}/articles/${article.slug}`;

  return {
    title,
    description,
    authors: [{ name: 'حجت الاسلام دکتر زنجیرزن حسینی', url: SITE_URL }],
    openGraph: {
      title,
      description,
      url,
      siteName: 'پایگاه رسمی حجت الاسلام دکتر زنجیرزن حسینی (حیات)',
      type: 'article',
      locale: 'fa_IR',
      authors: ['حجت الاسلام دکتر زنجیرزن حسینی'],
      images: [
        {
          url: `${SITE_URL}/images/ostad_zanjirzan.jpg`,
          width: 800,
          height: 600,
          alt: title,
        },
      ],
    },
    twitter: {
      card: 'summary_large_image',
      title,
      description,
      images: [`${SITE_URL}/images/ostad_zanjirzan.jpg`],
    },
    alternates: {
      canonical: url,
    },
  };
}

export default async function ArticleDetailPage({ params }: Props) {
  const { slug } = await params;
  const article = await resolveArticleForSsr(slug);

  if (!article) {
    notFound();
  }

  const scholarlyArticleJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'ScholarlyArticle',
    headline: article.title_fa || article.title,
    description: article.abstract_fa || article.abstract,
    image: 'https://zanjirzan.ir/images/ostad_zanjirzan.jpg',
    datePublished: article.publishDate_en || article.publishDate,
    inLanguage: 'fa-IR',
    author: {
      '@type': 'Person',
      name: 'حجت الاسلام دکتر زنجیرزن حسینی',
      jobTitle: 'استاد سطوح عالی و خارج حوزه علمیه، پژوهشگر علوم عقلی و نقلی',
      url: 'https://zanjirzan.ir',
    },
    publisher: {
      '@type': 'Organization',
      name: 'پایگاه علمی و پژوهشی حیات',
      url: 'https://zanjirzan.ir',
    },
    mainEntityOfPage: {
      '@type': 'WebPage',
      '@id': `https://zanjirzan.ir/articles/${article.slug}`,
    },
  };

  const breadcrumbJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: [
      {
        '@type': 'ListItem',
        position: 1,
        name: 'صفحه نخست',
        item: 'https://zanjirzan.ir',
      },
      {
        '@type': 'ListItem',
        position: 2,
        name: 'مقالات علمی',
        item: 'https://zanjirzan.ir/articles',
      },
      {
        '@type': 'ListItem',
        position: 3,
        name: article.title_fa || article.title,
        item: `https://zanjirzan.ir/articles/${article.slug}`,
      },
    ],
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeJsonLd(scholarlyArticleJsonLd) }}
      />
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeJsonLd(breadcrumbJsonLd) }}
      />
      <ArticleDetailClient slug={slug} />
    </>
  );
}
