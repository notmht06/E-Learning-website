'use client';

import * as React from 'react';
import { useState, useMemo } from 'react';
import Link from 'next/link';
import { AnimatePresence, motion } from 'motion/react';
import { ArrowLeft, Headphones, Video, Radio } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { AudioCourse, CourseCategory, Book } from '@/lib/data';
import { MasterpieceCourseCard } from '@/components/catalog';
import { triggerTactileHaptic } from '@/lib/haptics';
import { getLocalizedCourse } from '@/lib/localization';

interface CatalogBandProps {
  id: string;
  badge: string;
  title: string;
  items: AudioCourse[];
  viewAllHref: string;
  viewAllLabel: string;
  allLabel: string;
  offlineLabel: string;
  onlineLabel: string;
  toLocale: (val: number | string) => string;
  localizeHref: (path: string) => string;
  prioritizeOnlineIds?: string[];
  emptyMessage?: string;
  variant?: 'list' | 'cards';
}

function CatalogBand({
  id,
  badge,
  title,
  items,
  viewAllHref,
  viewAllLabel,
  allLabel,
  offlineLabel,
  onlineLabel,
  toLocale,
  localizeHref,
  prioritizeOnlineIds = [],
  emptyMessage,
  variant = 'cards',
}: CatalogBandProps) {
  const { currentLang, dict } = useLanguage();
  const [filterType, setFilterType] = useState<string>('all');

  const filteredItems = useMemo(() => {
    const matched = items.filter((c) => {
      if (filterType === 'offline') return c.course_type === 'offline';
      if (filterType === 'online') return c.course_type === 'online';
      return true;
    });

    if (prioritizeOnlineIds.length > 0 && filterType !== 'offline') {
      const prioritySet = new Set(prioritizeOnlineIds);
      matched.sort((a, b) => {
        const aP = prioritySet.has(a.id) ? 0 : 1;
        const bP = prioritySet.has(b.id) ? 0 : 1;
        return aP - bP;
      });
    }

    return matched.slice(0, 6);
  }, [items, filterType, prioritizeOnlineIds]);

  const filterOptions = [
    { id: 'all', label: allLabel },
    { id: 'offline', label: offlineLabel },
    { id: 'online', label: onlineLabel },
  ];

  return (
    <div id={id} className="space-y-6 scroll-mt-24">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-1">
        <div className="space-y-1">
          <span className="text-[13px] font-bold text-[#B85D36] dark:text-[#E08A63] block">
            {badge}
          </span>
          <h2 className="text-xl sm:text-2xl font-bold text-[#1F1A17] dark:text-[#FAF7F2] tracking-tight">
            {title}
          </h2>
        </div>

        <div className="flex flex-wrap items-center justify-between sm:justify-end gap-3">
          {/* Minimal Clean Filter Links */}
          <div className="flex items-center gap-1 bg-[#EFECE5]/80 dark:bg-[#211E1B] p-1 rounded-xl">
            {filterOptions.map((opt) => {
              const active = filterType === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => {
                    triggerTactileHaptic('tick');
                    setFilterType(opt.id);
                  }}
                  className={`px-3 py-1.5 rounded-lg text-[13px] font-semibold transition-colors cursor-pointer ${
                    active
                      ? 'bg-white dark:bg-[#181614] text-[#B85D36] dark:text-[#E08A63] shadow-2xs'
                      : 'text-[#6E655F] dark:text-[#A89F96] hover:text-[#1F1A17] dark:hover:text-[#FAF7F2]'
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>

          {items.length > 0 && (
            <Link
              href={localizeHref(viewAllHref)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[13px] sm:text-sm font-bold text-[#B85D36] dark:text-[#E08A63] hover:bg-[#FBF0EB] dark:hover:bg-[#211E1B] transition-colors shrink-0 group"
            >
              <span>{viewAllLabel}</span>
              <ArrowLeft className="w-3.5 h-3.5 rtl:rotate-0 ltr:rotate-180 group-hover:-translate-x-0.5 transition-transform" />
            </Link>
          )}
        </div>
      </div>

      {filteredItems.length > 0 ? (
        <AnimatePresence mode="wait">
          {variant === 'list' ? (
            <motion.div
              key={`${id}-${filterType}-list`}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
              className="grid grid-cols-1 md:grid-cols-2 gap-3.5"
            >
              {filteredItems.map((course, idx) => {
                const loc = getLocalizedCourse(course, currentLang);
                const itemTitle = loc?.title || course.title_fa;
                const isOnline = course.course_type === 'online';
                const priceText = loc?.price || course.price_fa || dict.ui_free_endowment;
                const formatLabel = isOnline
                  ? 'آنلاین'
                  : course.media_type === 'video'
                  ? 'ویدیویی'
                  : 'صوتی';
                const Icon = isOnline ? Radio : course.media_type === 'video' ? Video : Headphones;

                return (
                  <motion.div
                    key={course.id}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.24, delay: idx * 0.04, ease: [0.22, 1, 0.36, 1] }}
                  >
                    <Link
                      href={localizeHref(`/courses/${course.id}`)}
                      className="rounded-[18px] surface-card-interactive p-4 flex items-center justify-between gap-4 group cursor-pointer h-full"
                    >
                      <div className="flex items-center gap-3.5 min-w-0">
                        <div className="w-11 h-11 rounded-2xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center shrink-0 group-hover:bg-[#B85D36] group-hover:text-white dark:group-hover:bg-[#E08A63] dark:group-hover:text-[#1F1A17] transition-colors">
                          <Icon className="w-5 h-5" />
                        </div>
                        <div className="min-w-0 space-y-1">
                          <h3 className="text-[15px] font-bold text-[#1F1A17] dark:text-[#FAF7F2] group-hover:text-[#B85D36] dark:group-hover:text-[#E08A63] transition-colors truncate">
                            {itemTitle}
                          </h3>
                          <div className="flex items-center gap-2 text-[13px] text-[#6E655F] dark:text-[#A89F96]">
                            <span>{formatLabel}</span>
                            <span>·</span>
                            <span className="font-medium text-[#B85D36] dark:text-[#E08A63]">{priceText}</span>
                          </div>
                        </div>
                      </div>
                      <ArrowLeft className="w-4 h-4 text-[#6E655F] group-hover:text-[#B85D36] dark:group-hover:text-[#E08A63] rtl:rotate-0 ltr:rotate-180 group-hover:-translate-x-1 transition-all shrink-0" />
                    </Link>
                  </motion.div>
                );
              })}
            </motion.div>
          ) : (
            <motion.div
              key={`${id}-${filterType}-cards`}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
              className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 items-stretch"
            >
              {filteredItems.map((course, idx) => (
                <motion.div
                  key={course.id}
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.26, delay: idx * 0.05, ease: [0.22, 1, 0.36, 1] }}
                  className="h-full"
                >
                  <MasterpieceCourseCard course={course} index={idx} />
                </motion.div>
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      ) : (
        <div className="rounded-[20px] surface-card p-8 text-center text-sm text-[#6E655F] dark:text-[#A89F96]">
          {emptyMessage || 'موردی در این بخش ثبت نشده است.'}
        </div>
      )}
    </div>
  );
}

interface CourseCatalogBentoProps {
  courses: AudioCourse[];
  categories: CourseCategory[];
  onOpenBookReader?: (bookId: string) => void;
  onAddToCart?: (book: Book) => void;
}

export function CourseCatalogBento({ courses }: CourseCatalogBentoProps) {
  const { dict, toLocale, localizeHref } = useLanguage();

  const lecturesList = useMemo(
    () => courses.filter((c) => c.content_kind !== 'studio_course'),
    [courses]
  );

  const studioCoursesList = useMemo(
    () => courses.filter((c) => c.content_kind === 'studio_course'),
    [courses]
  );

  return (
    <section id="catalog" className="max-w-6xl mx-auto px-4 sm:px-6 w-full space-y-14 text-start">
      {/* بخش اول: دروس و نشست‌ها (لیست ردیفی تمیز بدون تصاویر تکراری) */}
      <CatalogBand
        id="lectures"
        variant="list"
        badge={dict.lectures_section_badge || 'آرشیو دروس حوزوی و دانشگاهی'}
        title={dict.lectures_section_title || 'دروس و نشست‌ها'}
        items={lecturesList}
        viewAllHref="/lectures"
        viewAllLabel={dict.lectures_view_all || 'مشاهده همه'}
        allLabel="همه"
        offlineLabel="آفلاین"
        onlineLabel="آنلاین"
        toLocale={toLocale}
        localizeHref={localizeHref}
        prioritizeOnlineIds={['course-online-nihayat-al-dirayah', 'course-online-shifa-ilahiyyat']}
      />

      {/* بخش دوم: دوره‌های آموزشی (ویژه و استودیویی) */}
      <CatalogBand
        id="courses"
        variant="cards"
        badge={dict.courses_section_badge || 'دوره‌های ویژه و استودیویی'}
        title={dict.courses_section_title || 'دوره‌های آموزشی'}
        items={studioCoursesList}
        viewAllHref="/courses"
        viewAllLabel={dict.courses_view_all || 'مشاهده همه'}
        allLabel="همه"
        offlineLabel="ویدیویی"
        onlineLabel="آنلاین"
        toLocale={toLocale}
        localizeHref={localizeHref}
        emptyMessage="دوره‌های ویژه استودیویی به‌زودی در این بخش منتشر می‌شوند."
      />
    </section>
  );
}
