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
    <section id="hero" className="max-w-5xl mx-auto px-4 sm:px-6 w-full pt-5 sm:pt-8 pb-2">
      {/* EduMe + @whosajid Soft Elevated Card */}
      <div className="relative rounded-[24px] surface-card p-7 sm:p-11 space-y-6 sm:space-y-7 text-center overflow-hidden">
        {/* 1. Scholar Status Pill */}
        <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full text-[13px] font-bold bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] mx-auto">
          <span className="w-1.5 h-1.5 rounded-full bg-[#D49A4E]" />
          <span>{heroBadge}</span>
        </div>

        {/* 2. Official Scholar Title H1 & Subtitle */}
        <div className="space-y-3 max-w-2xl mx-auto">
          <h1 className="text-2xl sm:text-4xl font-extrabold text-[#1F1A17] dark:text-[#FAF7F2] tracking-tight leading-snug">
            {getScholarName(currentLang)}
          </h1>
          <p className="text-sm sm:text-base text-[#6E655F] dark:text-[#A89F96] font-normal leading-relaxed max-w-xl mx-auto text-balance">
            {subtitle}
          </p>
        </div>

        {/* 3. Hero Instant Search Console */}
        <div className="pt-1">
          <HeroInstantSearch />
        </div>

        {/* 4. Action CTAs */}
        <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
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
            className="px-5 py-3 rounded-xl bg-[#EFECE5] hover:bg-[#E6DFD5] dark:bg-[#211E1B] dark:hover:bg-[#2A2622] text-[#1F1A17] dark:text-[#FAF7F2] text-sm font-semibold transition-[background-color,transform] duration-200 flex items-center gap-2 cursor-pointer active:scale-[0.97]"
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
