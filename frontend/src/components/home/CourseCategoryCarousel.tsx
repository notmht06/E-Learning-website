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
            <span className="w-1.5 h-1.5 rounded-full bg-[#1B3B6F] dark:bg-[#6B94E8]" />
            <span className="text-[13px] font-bold text-[#1B3B6F] dark:text-[#6B94E8]">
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
            className="text-[13px] sm:text-sm font-bold text-[#1B3B6F] dark:text-[#6B94E8] hover:underline flex items-center gap-1 group/all py-1.5 px-3 rounded-lg hover:bg-[#1B3B6F]/10 transition-colors"
          >
            <span>{dict.lectures_view_all || dict.courses_view_all}</span>
            <ArrowLeft className="w-3.5 h-3.5 rtl:rotate-0 ltr:rotate-180 rtl:group-hover/all:-translate-x-1 ltr:group-hover/all:translate-x-1 transition-transform" />
          </Link>

          <div className="hidden sm:flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => handleScroll('prev')}
              aria-label="Previous Category"
              className="w-8 h-8 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#141518] text-zinc-700 dark:text-zinc-300 hover:border-[#1B3B6F]/50 hover:text-[#1B3B6F] dark:hover:text-[#6B94E8] flex items-center justify-center transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 active:scale-90 cursor-pointer shadow-xs"
            >
              <ChevronRight className="w-4 h-4 rtl:block ltr:hidden" />
              <ChevronLeft className="w-4 h-4 rtl:hidden ltr:block" />
            </button>
            <button
              type="button"
              onClick={() => handleScroll('next')}
              aria-label="Next Category"
              className="w-8 h-8 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#141518] text-zinc-700 dark:text-zinc-300 hover:border-[#1B3B6F]/50 hover:text-[#1B3B6F] dark:hover:text-[#6B94E8] flex items-center justify-center transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 active:scale-90 cursor-pointer shadow-xs"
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
              className="snap-start shrink-0 w-[235px] sm:w-[250px] rounded-2xl border border-[#E5E7EB] dark:border-zinc-800/80 bg-white dark:bg-[#141518] p-5 flex flex-col gap-3.5 hover:border-[#1B3B6F]/50 dark:hover:border-[#6B94E8]/50 hover:-translate-y-1 hover:shadow-lg hover:shadow-[#1B3B6F]/5 dark:hover:shadow-black/40 transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] group cursor-pointer"
            >
              {/* Minimal Icon Badge */}
              <div className="w-10 h-10 rounded-xl bg-[#EEF2F9] dark:bg-[#6B94E8]/15 text-[#1B3B6F] dark:text-[#6B94E8] flex items-center justify-center group-hover:bg-[#1B3B6F] group-hover:text-white dark:group-hover:bg-[#6B94E8] dark:group-hover:text-[#0C0D0E] transition-colors duration-300">
                <IconComponent className="w-5 h-5" />
              </div>

              {/* Card Body: Title & Concise Excerpt */}
              <div className="space-y-1.5">
                <h3 className="font-bold text-base text-[#111827] dark:text-zinc-100 group-hover:text-[#1B3B6F] dark:group-hover:text-[#6B94E8] transition-colors leading-snug">
                  {name}
                </h3>
                <p className="text-[13px] text-[#4B5563] dark:text-zinc-400 line-clamp-2 leading-relaxed">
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
