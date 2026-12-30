'use client';

import React from 'react';
import Link from 'next/link';
import {
  GraduationCap,
  BookOpen,
  Calendar,
  Layers,
  ArrowRight,
  ArrowLeft,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';
import { triggerTactileHaptic } from '@/lib/haptics';

interface CourseInstructorCardProps {
  className?: string;
}

export function CourseInstructorCard({ className = '' }: CourseInstructorCardProps) {
  const { currentLang, dict, toLocale, localizeHref } = useLanguage();
  const { siteConfig } = useData();

  const scholarName =
    currentLang === 'en'
      ? (siteConfig?.scholar_name_en || 'Hojjat al-Islam Dr. Zanjirzan Hosseini')
      : currentLang === 'ar'
      ? (siteConfig?.scholar_name_ar || 'حجة الإسلام الدكتور زنجير زن حسيني')
      : (siteConfig?.scholar_name_fa || dict.ui_hojjat_al_islam_dr_zanjirzan_hosseini);

  const scholarTitle = dict.course_scholar_title_desc;

  const bio =
    (currentLang === 'en' && siteConfig?.bio_en)
      ? siteConfig.bio_en
      : (currentLang === 'ar' && siteConfig?.bio_ar)
      ? siteConfig.bio_ar
      : (currentLang === 'fa' && siteConfig?.bio_fa)
      ? siteConfig.bio_fa
      : dict.ui_professor_of_advanced_seminary_studies;

  const rawYears = siteConfig?.stat_years ? String(siteConfig.stat_years).trim() : '';
  const rawBooks = siteConfig?.stat_books ? String(siteConfig.stat_books).trim() : '';
  const statExperience = rawYears
    ? rawYears.includes('سال')
      ? `${toLocale(rawYears)} تدریس خارج`
      : `${toLocale(rawYears)} سال تدریس خارج`
    : dict.course_instructor_stat_experience;
  const statBooks = rawBooks
    ? rawBooks.includes('دوره')
      ? `${toLocale(rawBooks)} درس‌گفتار تخصصی`
      : rawBooks.includes('کتاب')
      ? toLocale(rawBooks)
      : `تألیف ${toLocale(rawBooks)} عنوان کتاب مرجع`
    : dict.course_instructor_stat_books;

  const t = {
    heading: dict.course_instructor_heading,
    stat_courses: dict.course_instructor_stat_courses,
    stat_experience: statExperience,
    stat_books: statBooks,
    btn_courses: dict.course_instructor_courses_btn,
  };

  return (
    <section
      aria-label="کارت معرفی استاد"
      className={`bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] rounded-3xl p-6 sm:p-8 space-y-6 shadow-xs text-start ${className}`}
    >
      <div className="flex items-center gap-2 pb-3 border-b border-[#E6DFD5] dark:border-[#24262D]">
        <GraduationCap className="w-5 h-5 text-[#B85D36] dark:text-[#E08A63]" />
        <h2 className="text-base sm:text-lg font-bold text-zinc-900 dark:text-zinc-100">
          {t.heading}
        </h2>
      </div>

      <div className="flex flex-col sm:flex-row items-start sm:items-center gap-5">
        <div className="relative shrink-0">
          <img
            src="/images/ostad_zanjirzan.jpg"
            alt={scholarName}
            className="w-20 h-20 rounded-full object-cover border-2 border-[#B85D36]/50 dark:border-[#E08A63]/60 shadow-md p-0.5"
          />
        </div>

        <div className="space-y-1 min-w-0">
          <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
            {scholarName}
          </h3>
          <p className="text-xs font-mono text-[#B85D36] dark:text-[#E08A63]">
            {scholarTitle}
          </p>
          <p className="text-xs text-zinc-600 dark:text-zinc-300 leading-[1.75] pt-1 text-start">
            {bio}
          </p>
        </div>
      </div>

      {/* 3 Pillars / Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
        <div className="p-3.5 rounded-2xl bg-zinc-50 dark:bg-[#1C1E22] border border-zinc-200 dark:border-zinc-800 space-y-1">
          <Layers className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
          <span className="block text-xs font-bold text-zinc-900 dark:text-zinc-100">
            {t.stat_courses}
          </span>
        </div>

        <div className="p-3.5 rounded-2xl bg-zinc-50 dark:bg-[#1C1E22] border border-zinc-200 dark:border-zinc-800 space-y-1">
          <Calendar className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
          <span className="block text-xs font-bold text-zinc-900 dark:text-zinc-100">
            {t.stat_experience}
          </span>
        </div>

        <div className="p-3.5 rounded-2xl bg-zinc-50 dark:bg-[#1C1E22] border border-zinc-200 dark:border-zinc-800 space-y-1">
          <BookOpen className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
          <span className="block text-xs font-bold text-zinc-900 dark:text-zinc-100">
            {t.stat_books}
          </span>
        </div>
      </div>

      {/* Action Link */}
      <div className="pt-2">
        <Link
          href={localizeHref('/courses')}
          onClick={() => triggerTactileHaptic('tick')}
          className="inline-flex items-center gap-2 text-xs font-bold text-[#B85D36] dark:text-[#E08A63] rounded-xl border border-[#E6DFD5] dark:border-[#2A2622] bg-white/80 dark:bg-[#181614] px-3 py-1.5 transition-colors duration-200 hover:border-[#B85D36]/55 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/55 dark:hover:bg-[#241B16] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35 cursor-pointer"
        >
          <span>{t.btn_courses}</span>
          {currentLang === 'en' ? (
            <ArrowRight className="w-3.5 h-3.5" />
          ) : (
            <ArrowLeft className="w-3.5 h-3.5" />
          )}
        </Link>
      </div>
    </section>
  );
}
