'use client';

import * as React from 'react';
import { useState, useMemo } from 'react';
import Link from 'next/link';
import { ArrowLeft } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { AudioCourse, CourseCategory, Book } from '@/lib/data';
import { MasterpieceCourseCard } from '@/components/catalog';
import { triggerTactileHaptic } from '@/lib/haptics';
import { Tabs, TabsList, TabsTrigger, Button } from '@/components/ui';

interface CatalogBandProps {
  id: string;
  badge: string;
  title: string;
  items: AudioCourse[];
  viewAllHref: string;
  viewAllLabel: string;
  countSuffix: string;
  allLabel: string;
  offlineLabel: string;
  onlineLabel: string;
  toLocale: (val: number | string) => string;
  localizeHref: (path: string) => string;
  prioritizeOnlineIds?: string[];
  emptyMessage?: string;
}

function CatalogBand({
  id,
  badge,
  title,
  items,
  viewAllHref,
  viewAllLabel,
  countSuffix,
  allLabel,
  offlineLabel,
  onlineLabel,
  toLocale,
  localizeHref,
  prioritizeOnlineIds = [],
  emptyMessage,
}: CatalogBandProps) {
  const [filterType, setFilterType] = useState<string>('all');

  const offlineCount = useMemo(
    () => items.filter((c) => c.course_type === 'offline').length,
    [items]
  );
  const onlineCount = useMemo(
    () => items.filter((c) => c.course_type === 'online').length,
    [items]
  );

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

  return (
    <div id={id} className="space-y-6 scroll-mt-24">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#E5E7EB] dark:border-[#22242A] pb-4">
        <div className="space-y-1">
          <span className="text-[13px] font-bold tracking-normal text-[#1B3B6F] dark:text-[#6B94E8] block">
            {badge}
          </span>
          <h2 className="text-xl sm:text-2xl font-bold text-[#0C0D0E] dark:text-[#FFFFFF] tracking-tight">
            {title}
          </h2>
        </div>

        <Tabs
          value={filterType}
          onValueChange={(val) => {
            triggerTactileHaptic('tick');
            setFilterType(val);
          }}
        >
          <TabsList>
            <TabsTrigger value="all" className="gap-1.5 text-[13px]">
              <span>{allLabel}</span>
              <span className="text-xs opacity-75">({toLocale(items.length)})</span>
            </TabsTrigger>
            <TabsTrigger value="offline" className="gap-1.5 text-[13px]">
              <span>{offlineLabel}</span>
              <span className="text-xs opacity-75">({toLocale(offlineCount)})</span>
            </TabsTrigger>
            <TabsTrigger value="online" className="gap-1.5 text-[13px]">
              <span>{onlineLabel}</span>
              <span className="text-xs opacity-75">({toLocale(onlineCount)})</span>
            </TabsTrigger>
          </TabsList>
        </Tabs>
      </div>

      {filteredItems.length > 0 ? (
        <div
          key={`${id}-${filterType}`}
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 items-stretch animate-in fade-in zoom-in-[0.99] duration-200 ease-out"
        >
          {filteredItems.map((course, idx) => (
            <MasterpieceCourseCard key={course.id} course={course} index={idx} />
          ))}
        </div>
      ) : (
        <div className="rounded-2xl border border-dashed border-[#E5E7EB] dark:border-[#27282D] bg-white/60 dark:bg-[#141518]/60 p-8 text-center text-sm text-zinc-600 dark:text-zinc-400">
          {emptyMessage || 'موردی در این بخش ثبت نشده است.'}
        </div>
      )}

      {items.length > 0 && (
        <div className="pt-2 flex justify-center">
          <Button asChild variant="outline" size="default" className="font-bold text-[13px] sm:text-sm gap-2 px-5 py-2.5">
            <Link href={localizeHref(viewAllHref)}>
              <span>
                {viewAllLabel} ({toLocale(items.length)} {countSuffix})
              </span>
              <ArrowLeft className="w-4 h-4 text-[#1B3B6F] dark:text-[#6B94E8] rtl:rotate-0 ltr:rotate-180" />
            </Link>
          </Button>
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
    <section id="catalog" className="max-w-6xl mx-auto px-4 sm:px-6 w-full space-y-16 text-start">
      {/* بخش اول: دروس و نشست‌ها (حوزوی، دانشگاهی، اسکای‌روم و تلگرام‌ها) */}
      <CatalogBand
        id="lectures"
        badge={dict.lectures_section_badge || 'آرشیو دروس حوزوی و دانشگاهی'}
        title={dict.lectures_section_title || 'دروس و نشست‌ها'}
        items={lecturesList}
        viewAllHref="/lectures"
        viewAllLabel={dict.lectures_view_all || 'مشاهده همه دروس و نشست‌ها'}
        countSuffix={dict.lectures_count_suffix || 'درس و نشست'}
        allLabel={dict.catalog_type_all || 'همه موارد'}
        offlineLabel={dict.catalog_type_offline || 'آفلاین (صوتی و ویدیویی)'}
        onlineLabel={dict.catalog_type_online || 'دروس آنلاین'}
        toLocale={toLocale}
        localizeHref={localizeHref}
        prioritizeOnlineIds={['course-online-nihayat-al-dirayah', 'course-online-shifa-ilahiyyat']}
      />

      {/* بخش دوم: دوره‌های آموزشی (ویژه و استودیویی) */}
      <CatalogBand
        id="courses"
        badge={dict.courses_section_badge || 'دوره‌های ویژه و استودیویی'}
        title={dict.courses_section_title || 'دوره‌های آموزشی'}
        items={studioCoursesList}
        viewAllHref="/courses"
        viewAllLabel={dict.courses_view_all || 'مشاهده تمام دوره‌ها'}
        countSuffix={dict.courses_count_suffix || 'دوره'}
        allLabel={dict.catalog_type_all || 'همه موارد'}
        offlineLabel={dict.catalog_type_offline || 'آفلاین (ویدیویی)'}
        onlineLabel={dict.catalog_type_online || 'دوره‌های آنلاین'}
        toLocale={toLocale}
        localizeHref={localizeHref}
        emptyMessage="دوره‌های ویژه استودیویی به‌زودی در این بخش منتشر می‌شوند."
      />
    </section>
  );
}
