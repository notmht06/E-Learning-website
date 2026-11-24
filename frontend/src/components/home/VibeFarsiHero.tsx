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
    <section id="hero" className="w-full bg-white dark:bg-[#0C0D0E] border-b border-[#E5E7EB] dark:border-[#22242A]">
      <div className="max-w-4xl mx-auto px-4 sm:px-6 py-10 sm:py-14 space-y-6 text-center">
        {/* 1. Scholar Status Pill */}
        <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full text-xs sm:text-[13px] font-bold bg-[#EEF2F9] dark:bg-[#6B94E8]/15 text-[#1B3B6F] dark:text-[#6B94E8] border border-[#1B3B6F]/15 dark:border-[#6B94E8]/25 mx-auto">
          <span className="w-1.5 h-1.5 rounded-full bg-[#B47B38] dark:bg-[#D4A15E]" />
          <span>{heroBadge}</span>
        </div>

        {/* 2. Official Scholar Title H1 & Subtitle */}
        <div className="space-y-3 max-w-2xl mx-auto">
          <h1 className="text-2xl sm:text-4xl font-extrabold text-[#111827] dark:text-zinc-50 tracking-tight leading-snug">
            {getScholarName(currentLang)}
          </h1>
          <p className="text-sm sm:text-base text-[#4B5563] dark:text-zinc-400 font-normal leading-relaxed max-w-xl mx-auto text-balance">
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
            className="px-6 py-2.5 rounded-xl bg-[#1B3B6F] hover:bg-[#142D57] text-white text-sm font-bold shadow-xs transition duration-200 flex items-center gap-2 cursor-pointer active:scale-95"
          >
            <Headphones className="w-4 h-4" />
            <span>{lecturesBtn}</span>
          </Link>
          <Link
            href={localizeHref('/courses')}
            className="px-5 py-2.5 rounded-xl border border-[#1B3B6F]/25 dark:border-[#6B94E8]/30 bg-white dark:bg-[#141518] hover:bg-[#EEF2F9] dark:hover:bg-zinc-800 text-[#1B3B6F] dark:text-[#6B94E8] text-sm font-bold transition duration-200 flex items-center gap-2 cursor-pointer active:scale-95"
          >
            <span>{coursesBtn}</span>
          </Link>
          <Link
            href={localizeHref('/roadmap')}
            className="px-5 py-2.5 rounded-xl border border-[#E5E7EB] dark:border-[#27282D] bg-white dark:bg-[#141518] hover:bg-[#F6F7F9] dark:hover:bg-zinc-800 text-[#111827] dark:text-zinc-200 text-sm font-semibold transition duration-200 flex items-center gap-2 cursor-pointer active:scale-95"
          >
            <Compass className="w-4 h-4 text-[#B47B38] dark:text-[#D4A15E]" />
            <span>{roadmapBtn}</span>
          </Link>
        </div>
      </div>
    </section>
  );
}

export default VibeFarsiHero;
