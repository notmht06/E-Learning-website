'use client';

import React from 'react';
import Link from 'next/link';
import {
  Compass,
  Headphones,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';
import { getScholarName } from '@/lib/constants';
import { HeroInstantSearch } from './HeroInstantSearch';

export function VibeFarsiHero() {
  const { currentLang, dict, localizeHref = (p) => p } = useLanguage();
  const { siteConfig } = useData();

  const heroBadge =
    (currentLang === 'fa' && siteConfig?.hero_title_fa && siteConfig.hero_title_fa !== 'تست')
      ? siteConfig.hero_title_fa
      : (currentLang === 'ar' && siteConfig?.hero_title_ar)
      ? siteConfig.hero_title_ar
      : (currentLang === 'en' && siteConfig?.hero_title_en)
      ? siteConfig.hero_title_en
      : (dict.hero_badge || 'پایگاه رسمی دروس و آثار علوم عقلی');

  const subtitle =
    (currentLang === 'fa' && siteConfig?.hero_subtitle_fa && siteConfig.hero_subtitle_fa !== 'تست')
      ? siteConfig.hero_subtitle_fa
      : (currentLang === 'ar' && siteConfig?.hero_subtitle_ar)
      ? siteConfig.hero_subtitle_ar
      : (currentLang === 'en' && siteConfig?.hero_subtitle_en)
      ? siteConfig.hero_subtitle_en
      : (dict.hero_subtitle || 'ارائه اجتهادی و برهانی متون حکمت متعالیه، اشراق، منطق و اصول با استریم صوتی و تصویری، تقریرات منقح و همراهی دستیار هوشمند علمی.');

  const lecturesBtn = dict.hero_all_lectures_btn || dict.nav_lectures_sessions || 'دروس و نشست‌ها';
  const coursesBtn = dict.hero_all_courses_btn || dict.nav_courses || 'مشاهده دوره‌ها';
  const roadmapBtn = dict.hero_roadmap_btn || dict.nav_roadmap || 'سیر مطالعاتی';

  return (
    <section id="hero" className="max-w-4xl mx-auto px-4 sm:px-6 w-full pt-8 sm:pt-12 pb-2 text-center">
      <div className="space-y-5">
        {/* Official Scholar Title H1 & Concise Subtitle */}
        <h1 className="text-2xl sm:text-4xl font-extrabold text-[#1F1A17] dark:text-[#FAF7F2] tracking-tight leading-snug">
          {getScholarName(currentLang)}
        </h1>
        <p className="text-sm sm:text-base text-[#6E655F] dark:text-[#A89F96] font-normal leading-relaxed max-w-xl mx-auto text-balance">
          {subtitle}
        </p>

        {/* Clean Action CTAs */}
        <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
          <Link
            href={localizeHref('/lectures')}
            className="px-6 py-3 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-sm font-bold shadow-xs transition-[background-color,transform,box-shadow] duration-200 flex items-center gap-2 cursor-pointer active:scale-[0.97]"
          >
            <Headphones className="w-4 h-4" />
            <span>{lecturesBtn}</span>
          </Link>
          <Link
            href={localizeHref('/courses')}
            className="px-5 py-3 rounded-xl bg-[#FBF0EB] hover:bg-[#F5E2D8] dark:bg-[#E08A63]/15 dark:hover:bg-[#E08A63]/25 text-[#B85D36] dark:text-[#E08A63] text-sm font-bold transition-[background-color,transform] duration-200 flex items-center gap-2 cursor-pointer active:scale-[0.97]"
          >
            <span>{coursesBtn}</span>
          </Link>
          <Link
            href={localizeHref('/roadmap')}
            className="px-4 py-3 rounded-xl text-[#6E655F] hover:text-[#1F1A17] dark:text-[#A89F96] dark:hover:text-[#FAF7F2] text-sm font-semibold transition-colors flex items-center gap-1.5 cursor-pointer"
          >
            <Compass className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <span>{roadmapBtn}</span>
          </Link>
        </div>
      </div>
    </section>
  );
}

export default VibeFarsiHero;
