import React from 'react';
import { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { coursesDatabase } from '@/lib/data';
import { CourseDetailClient } from './CourseDetailClient';
import { serializeJsonLd } from '@/lib/jsonLd';

export const dynamic = 'force-dynamic';

interface Props {
  params: Promise<{ id: string }>;
}

const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL || 'https://zanjirzanhosseini.ir').replace(/\/$/, '');
const BACKEND_BASE = (
  process.env.BACKEND_INTERNAL_URL ||
  (process.env.NEXT_PUBLIC_API_URL ? process.env.NEXT_PUBLIC_API_URL.replace(/\/api\/v1\/?$/, '') : '') ||
  'http://127.0.0.1:8000'
).replace(/\/$/, '');

async function resolveCourseForSsr(id: string) {
  try {
    const res = await fetch(`${BACKEND_BASE}/api/v1/courses/${encodeURIComponent(id)}`, {
      cache: 'no-store',
      signal: AbortSignal.timeout(4000),
    });
    if (res.ok) {
      const bc = await res.json();
      if (bc && bc.id) {
        return {
          id: String(bc.id),
          title_fa: String(bc.title || bc.title_fa || id),
          desc_fa: String(bc.description || bc.desc_fa || ''),
          level_fa: String(bc.level || bc.level_fa || 'سطوح عالی و خارج'),
        };
      }
    }
    if (res.status === 404) {
      return null;
    }
  } catch {
    // Fallback to static seed catalog only if backend is unreachable during offline check
  }
  const staticCourse = coursesDatabase[id];
  if (!staticCourse) return null;
  return {
    id: staticCourse.id,
    title_fa: staticCourse.title_fa,
    desc_fa: staticCourse.desc_fa || '',
    level_fa: staticCourse.level_fa || 'سطوح عالی و خارج',
  };
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { id } = await params;
  const course = await resolveCourseForSsr(id);
  if (!course) {
    return {
      title: 'دوره مورد نظر یافت نشد | حجت الاسلام دکتر زنجیرزن حسینی',
      robots: { index: false, follow: false },
    };
  }
  const title = `${course.title_fa} | حجت الاسلام دکتر زنجیرزن حسینی`;
  const description = course.desc_fa || 'درس‌گفتارهای تحلیلی و تخصصی علوم عقلی و نقلی';
  const url = `${SITE_URL}/courses/${id}`;

  return {
    title,
    description,
    openGraph: {
      title,
      description,
      url,
      siteName: 'پایگاه رسمی حجت الاسلام دکتر زنجیرزن حسینی',
      images: [
        {
          url: `${SITE_URL}/images/ostad_zanjirzan.jpg`,
          width: 800,
          height: 600,
          alt: title,
        },
      ],
      type: 'website',
      locale: 'fa_IR',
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

export default async function CourseDetailPage({ params }: Props) {
  const { id } = await params;
  const course = await resolveCourseForSsr(id);
  if (!course) {
    notFound();
  }

  const courseJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Course',
    name: course.title_fa,
    description: course.desc_fa,
    provider: {
      '@type': 'Person',
      name: 'حجت الاسلام دکتر زنجیرزن حسینی',
      jobTitle: 'استاد سطوح عالی و خارج حوزه علمیه، پژوهشگر علوم عقلی و نقلی',
      url: SITE_URL,
      image: `${SITE_URL}/images/ostad_zanjirzan.jpg`,
    },
    courseCode: course.id,
    educationalLevel: course.level_fa || 'سطوح عالی و خارج',
    inLanguage: 'fa-IR',
  };

  const personJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Person',
    name: 'حجت الاسلام دکتر زنجیرزن حسینی',
    alternateName: ['دکتر زنجیرزن حسینی', 'Dr. Zanjirzan Hosseini'],
    jobTitle: 'استاد سطوح عالی و خارج حوزه علمیه، پژوهشگر علوم عقلی و نقلی',
    description: 'مدرس دروس خارج فقه، اصول، فلسفه، کلام، تفسیر و عرفان اسلامی',
    image: `${SITE_URL}/images/ostad_zanjirzan.jpg`,
    url: SITE_URL,
  };

  const faqJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: [
      {
        '@type': 'Question',
        name: 'مدرس این دوره تخصصی کیست؟',
        acceptedAnswer: {
          '@type': 'Answer',
          text: 'این دوره توسط حجت الاسلام دکتر زنجیرزن حسینی تدریس شده است.',
        },
      },
      {
        '@type': 'Question',
        name: 'سطح علمی و مخاطبان این درس چه کسانی هستند؟',
        acceptedAnswer: {
          '@type': 'Answer',
          text: `این دوره در سطح ${course.level_fa || 'سطوح عالی و خارج'} ویژه پژوهشگران و طلاب علوم دینی ارائه شده است.`,
        },
      },
    ],
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeJsonLd(courseJsonLd) }}
      />
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeJsonLd(personJsonLd) }}
      />
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeJsonLd(faqJsonLd) }}
      />
      <CourseDetailClient courseId={id} />
    </>
  );
}
