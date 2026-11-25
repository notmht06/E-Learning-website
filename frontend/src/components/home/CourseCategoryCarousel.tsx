'use client';

import React, { useRef } from 'react';
import Link from 'next/link';
import {
  Brain,
  Compass,
  ShieldCheck,
  Sparkles,
  Scroll,
  Scale,
  BookOpen,
  HeartHandshake,
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';
import { getLocalizedCategory } from '@/lib/localization';
import { triggerTactileHaptic } from '@/lib/haptics';

const CATEGORY_ICONS: Record<string, React.ElementType> = {
  Brain,
  Compass,
  ShieldCheck,
  Sparkles,
  Scroll,
  Scale,
  BookOpen,
  HeartHandshake,
};

export function CourseCategoryCarousel() {
  const { currentLang, dict, toLocale, localizeHref } = useLanguage();
  const { categories, courses } = useData();
  const scrollContainerRef = useRef<HTMLDivElement>(null);

  const allCourses = Object.values(courses);

  const handleScroll = (direction: 'next' | 'prev') => {
    triggerTactileHaptic('tick');
    if (!scrollContainerRef.current) return;
    const isRtl = currentLang === 'fa' || currentLang === 'ar';
    const scrollAmount = 300;
    const multiplier = direction === 'next' ? (isRtl ? -1 : 1) : (isRtl ? 1 : -1);

    scrollContainerRef.current.scrollBy({
      left: scrollAmount * multiplier,
      behavior: 'smooth',
    });
  };

  const getCourseCountForCategory = (catName: string, catSlug: string) => {
    return allCourses.filter(
      (c) =>
        c.subject === catName ||
        c.subject?.toLowerCase().includes(catSlug.toLowerCase()) ||
        c.subjectCategory === catName
    ).length;
  };

  return (
    <section className="max-w-6xl mx-auto px-4 sm:px-6 w-full py-4 select-none">
      {/* Header Row: Title, Subtitle & Prev/Next Controls */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[#B85D36] dark:bg-[#E08A63]" />
            <span className="text-[13px] font-bold text-[#B85D36] dark:text-[#E08A63]">
              {dict.hero_stat_2_num || '۸ رشته تخصصی'}
            </span>
          </div>
          <h2 className="text-xl sm:text-2xl font-bold text-zinc-900 dark:text-zinc-100 tracking-tight">
            {dict.ui_academic_branches_of_rational_sciences}
          </h2>
          <p className="text-sm text-zinc-600 dark:text-zinc-400 mt-1.5 max-w-2xl leading-relaxed">
            {dict.ui_explore_courses_categorized_across_eig}
          </p>
        </div>

        {/* Desktop Carousel Controls & View All Link */}
        <div className="flex items-center gap-3 shrink-0">
          <Link
            href={localizeHref('/lectures')}
            className="text-[13px] sm:text-sm font-bold text-[#B85D36] dark:text-[#E08A63] hover:underline flex items-center gap-1 group/all py-1.5 px-3 rounded-lg hover:bg-[#B85D36]/10 transition-colors"
          >
            <span>{dict.lectures_view_all || dict.courses_view_all}</span>
            <ArrowLeft className="w-3.5 h-3.5 rtl:rotate-0 ltr:rotate-180 rtl:group-hover/all:-translate-x-1 ltr:group-hover/all:translate-x-1 transition-transform" />
          </Link>

          <div className="hidden sm:flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => handleScroll('prev')}
              aria-label="Previous Category"
              className="w-8 h-8 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#181614] text-zinc-700 dark:text-zinc-300 hover:border-[#B85D36]/50 hover:text-[#B85D36] dark:hover:text-[#E08A63] flex items-center justify-center transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 active:scale-90 cursor-pointer shadow-xs"
            >
              <ChevronRight className="w-4 h-4 rtl:block ltr:hidden" />
              <ChevronLeft className="w-4 h-4 rtl:hidden ltr:block" />
            </button>
            <button
              type="button"
              onClick={() => handleScroll('next')}
              aria-label="Next Category"
              className="w-8 h-8 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#181614] text-zinc-700 dark:text-zinc-300 hover:border-[#B85D36]/50 hover:text-[#B85D36] dark:hover:text-[#E08A63] flex items-center justify-center transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 active:scale-90 cursor-pointer shadow-xs"
            >
              <ChevronLeft className="w-4 h-4 rtl:block ltr:hidden" />
              <ChevronRight className="w-4 h-4 rtl:hidden ltr:block" />
            </button>
          </div>
        </div>
      </div>

      {/* Horizontal Scrollable Carousel Container */}
      <div
        ref={scrollContainerRef}
        className="flex items-stretch gap-4 overflow-x-auto pb-4 pt-3 snap-x snap-mandatory scroll-smooth no-scrollbar"
        style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}
      >
        {categories.map((cat) => {
          const loc = getLocalizedCategory(cat, currentLang);
          const name = loc?.name || cat.name_fa || cat.name;
          const description = loc?.description || cat.description_fa || cat.description;
          const IconComponent = CATEGORY_ICONS[cat.iconName] || Compass;
          const count = getCourseCountForCategory(cat.name, cat.slug);

          return (
            <Link
              key={cat.id}
              href={localizeHref(`/lectures?subject=${encodeURIComponent(cat.name)}`)}
              className="snap-start shrink-0 w-[235px] sm:w-[250px] rounded-[20px] surface-card-interactive p-5 sm:p-6 flex flex-col gap-3.5 group cursor-pointer"
            >
              {/* Soft Tinted Icon Halo */}
              <div className="w-11 h-11 rounded-2xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center group-hover:bg-[#B85D36] group-hover:text-white dark:group-hover:bg-[#E08A63] dark:group-hover:text-[#1F1A17] transition-colors duration-300">
                <IconComponent className="w-5 h-5" />
              </div>

              {/* Card Body: Title & Concise Excerpt */}
              <div className="space-y-1.5">
                <h3 className="font-bold text-base text-[#1F1A17] dark:text-[#FAF7F2] group-hover:text-[#B85D36] dark:group-hover:text-[#E08A63] transition-colors leading-snug">
                  {name}
                </h3>
                <p className="text-[13px] text-[#6E655F] dark:text-[#A89F96] line-clamp-2 leading-relaxed">
                  {description}
                </p>
              </div>
            </Link>
          );
        })}
      </div>
    </section>
  );
}
