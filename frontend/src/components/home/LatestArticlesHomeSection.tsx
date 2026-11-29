'use client';

import React from 'react';
import Link from 'next/link';
import { ArrowLeft, Clock } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';
import { getLocalizedArticle } from '@/lib/localization';
import { scholarlyArticlesDatabase } from '@/lib/data';

export function LatestArticlesHomeSection() {
  const { dict, currentLang, localizeHref, toLocale } = useLanguage();
  const { articles: contextArticles } = useData();

  const articlesList =
    contextArticles && contextArticles.length > 0
      ? contextArticles
      : scholarlyArticlesDatabase;

  const topArticles = articlesList.slice(0, 3);

  return (
    <section
      aria-label={dict.articles_section_title || 'آخرین مقالات و رساله‌های علمی'}
      className="max-w-6xl mx-auto px-4 sm:px-6 w-full text-start"
    >
      {/* 1. Scholarly Section Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6 pb-1">
        <div className="space-y-1">
          <span className="text-[13px] font-bold text-[#B85D36] dark:text-[#E08A63] block">
            {dict.articles_home_badge || 'پژوهش‌های آکادمیک و رساله‌ها'}
          </span>
          <h2 className="text-xl sm:text-2xl font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            {dict.articles_home_title || 'آخرین مقالات و جستارهای برهانی'}
          </h2>
        </div>

        <Link
          href={localizeHref('/articles')}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[13px] sm:text-sm font-bold text-[#B85D36] dark:text-[#E08A63] hover:bg-[#FBF0EB] dark:hover:bg-[#211E1B] transition-colors shrink-0 group"
        >
          <span>{dict.articles_view_all || 'مشاهده همه'}</span>
          <ArrowLeft className="w-3.5 h-3.5 rtl:rotate-0 ltr:rotate-180 group-hover:-translate-x-0.5 transition-transform" />
        </Link>
      </div>

      {/* 2. Balanced 3-Column Minimalist Article Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5 items-stretch">
        {topArticles.map((art) => {
          const loc = getLocalizedArticle(art, currentLang);
          if (!loc) return null;

          const coverImg = (art as { cover_image?: string; thumbnail?: string }).cover_image || (art as { thumbnail?: string }).thumbnail;

          return (
            <Link
              key={art.id}
              href={localizeHref(`/articles/${loc.slug}`)}
              className="rounded-[20px] surface-card-interactive group flex flex-col justify-between overflow-hidden cursor-pointer"
            >
              {coverImg && (
                <div className="aspect-[16/9] w-full overflow-hidden bg-[#EFECE5] dark:bg-[#211E1B]">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={coverImg}
                    alt={loc.title}
                    className="w-full h-full object-cover group-hover:scale-[1.03] transition-transform duration-300"
                  />
                </div>
              )}

              <div className="p-5 sm:p-6 flex flex-col justify-between flex-1 space-y-4">
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2 text-[13px] text-[#6E655F] dark:text-[#A89F96] font-num">
                    <span className="inline-flex items-center px-2.5 py-1 rounded-lg bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] font-bold leading-none">
                      {loc.category}
                    </span>
                    <span className="inline-flex items-center gap-1.5 tabular-nums leading-none">
                      <Clock className="w-3.5 h-3.5 shrink-0" />
                      <span>{toLocale(loc.readTime)}</span>
                    </span>
                  </div>

                  <h3 className="text-[15px] sm:text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2] group-hover:text-[#B85D36] dark:group-hover:text-[#E08A63] transition-colors line-clamp-2 leading-snug">
                    {loc.title}
                  </h3>
                </div>

                <div className="pt-1 inline-flex items-center gap-1.5 text-[13px] font-bold text-[#B85D36] dark:text-[#E08A63] leading-none">
                  <span>مطالعه</span>
                  <ArrowLeft className="w-3.5 h-3.5 shrink-0 rtl:rotate-0 ltr:rotate-180 group-hover:-translate-x-0.5 transition-transform" />
                </div>
              </div>
            </Link>
          );
        })}
      </div>
    </section>
  );
}

export default LatestArticlesHomeSection;
