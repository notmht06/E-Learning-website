'use client';

import React, { useState, useEffect, Suspense, useMemo } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { AnimatePresence, motion } from 'motion/react';
import {
  Search,
  SlidersHorizontal,
  LayoutGrid,
  RotateCcw,
  X,
  ChevronLeft,
  ChevronRight,
  ArrowLeft,
  ArrowRight,
  Headphones,
  BookOpen,
} from 'lucide-react';
import { Navbar } from '@/components/Navbar';
import { CartModal } from '@/components/CartModal';
import { CourseCard } from '@/components/ui/CourseCard';
import { CourseCatalogSidebar } from '@/components/catalog/CourseCatalogSidebar';
import { CourseCatalogMobileFilterDrawer } from '@/components/catalog/CourseCatalogMobileFilterDrawer';
import { usePlayer } from '@/context/PlayerContext';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { useCart } from '@/context/CartContext';
import { getLocalizedCourse } from '@/lib/localization';
import { parseNumericPrice, matchesDiscipline } from '@/lib/utils';
import { triggerTactileHaptic } from '@/lib/haptics';
import { toLocaleDigits } from '@/lib/data';

export interface CourseCatalogViewProps {
  mode: 'lectures' | 'courses';
}

function CatalogContent({ mode }: CourseCatalogViewProps) {
  const searchParams = useSearchParams();
  const initialSubject = searchParams.get('subject') || 'all';
  const initialType = (searchParams.get('type') as 'all' | 'offline' | 'online') || 'all';

  const { currentLang, dict, localizeHref } = useLanguage();
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedType, setSelectedType] = useState<'all' | 'offline' | 'online'>(initialType);
  const [selectedSubject, setSelectedSubject] = useState<string>(initialSubject);
  const [onlyFree, setOnlyFree] = useState<boolean>(false);
  const [sortBy, setSortBy] = useState<string>('default');
  const COURSES_PER_PAGE = 9;
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [isMobileFilterOpen, setIsMobileFilterOpen] = useState<boolean>(false);

  const {
    items: cartItems,
    isOpen: isCartOpen,
    openCart,
    closeCart,
    removeItem,
  } = useCart();

  const { isPlaying, currentCourse } = usePlayer();
  const { courses, categories } = useData();

  useEffect(() => {
    const subjectParam = searchParams.get('subject');
    if (subjectParam) {
      setSelectedSubject(subjectParam);
    }
    const typeParam = searchParams.get('type');
    if (typeParam === 'offline' || typeParam === 'online' || typeParam === 'all') {
      setSelectedType(typeParam);
    }
  }, [searchParams]);

  // Reset pagination when filters change
  useEffect(() => {
    setCurrentPage(1);
  }, [searchQuery, selectedType, selectedSubject, onlyFree, sortBy, mode]);

  const isLectures = mode === 'lectures';

  // Multilingual Strings
  const t = useMemo(() => {
    const breadcrumbCurrent = isLectures
      ? dict.nav_lectures_sessions || 'دروس و نشست‌ها'
      : dict.nav_courses || 'دوره‌های آموزشی';

    const pageTitle = isLectures
      ? dict.lectures_page_title || 'دروس و نشست‌های علمی'
      : dict.courses_section_title || dict.catalog_courses_page_title;

    const pageSubtitle = isLectures
      ? dict.lectures_page_subtitle ||
        'آرشیو کامل دروس خارج، حلقات حوزوی و کلاس‌های دانشگاهی (صوتی همراه با پرسش و پاسخ و جلسات برخط)'
      : dict.catalog_courses_page_subtitle;

    const siblingHref = isLectures ? '/courses' : '/lectures';
    const siblingLabel = isLectures
      ? dict.courses_section_title || 'مشاهده دوره‌های استودیویی'
      : dict.lectures_page_title || 'مشاهده آرشیو دروس و نشست‌ها';

    if (currentLang === 'en') {
      return {
        breadcrumb_home: dict.nav_home,
        breadcrumb_current: breadcrumbCurrent,
        page_title: pageTitle,
        page_subtitle: pageSubtitle,
        siblingHref,
        siblingLabel,
        type_all: dict.catalog_type_all,
        type_offline: dict.catalog_type_offline,
        type_online: dict.catalog_type_online,
        search_ph: dict.catalog_search_courses_ph,
        empty_title: isLectures ? 'No lectures matched your criteria' : 'No courses found matching your criteria',
        empty_desc: 'Try adjusting your search terms or clearing your filters.',
        mobile_filter_btn: dict.catalog_filter_mobile_btn,
        sort_label: dict.catalog_sort_label,
        sort_default: dict.catalog_sort_default,
        sort_newest: dict.catalog_sort_newest,
        sort_popular: dict.catalog_sort_popular,
        view_grid: dict.catalog_view_grid,
        total_count_label: isLectures ? dict.lectures_count_suffix : dict.catalog_total_courses_count,
        clear_all: dict.catalog_filter_clear_all,
        free_badge: 'Free',
        active_filters_label: dict.catalog_active_filters_label,
        discipline_prefix: dict.catalog_filter_discipline_prefix,
        type_prefix: dict.catalog_filter_type_prefix,
      };
    }
    if (currentLang === 'ar') {
      return {
        breadcrumb_home: dict.nav_home,
        breadcrumb_current: breadcrumbCurrent,
        page_title: pageTitle,
        page_subtitle: pageSubtitle,
        siblingHref,
        siblingLabel,
        type_all: dict.catalog_type_all,
        type_offline: dict.catalog_type_offline,
        type_online: dict.catalog_type_online,
        search_ph: dict.catalog_search_courses_ph,
        empty_title: 'لم يتم العثور على دروس مطابقة',
        empty_desc: 'يرجى تجربة كلمات بحث أو فلاتر أخرى.',
        mobile_filter_btn: dict.catalog_filter_mobile_btn,
        sort_label: dict.catalog_sort_label,
        sort_default: dict.catalog_sort_default,
        sort_newest: dict.catalog_sort_newest,
        sort_popular: dict.catalog_sort_popular,
        view_grid: dict.catalog_view_grid,
        total_count_label: isLectures ? dict.lectures_count_suffix : dict.catalog_total_courses_count,
        clear_all: dict.catalog_filter_clear_all,
        free_badge: 'مجاني',
        active_filters_label: dict.catalog_active_filters_label,
        discipline_prefix: dict.catalog_filter_discipline_prefix,
        type_prefix: dict.catalog_filter_type_prefix,
      };
    }
    return {
      breadcrumb_home: dict.nav_home,
      breadcrumb_current: breadcrumbCurrent,
      page_title: pageTitle,
      page_subtitle: pageSubtitle,
      siblingHref,
      siblingLabel,
      type_all: dict.catalog_type_all,
      type_offline: dict.catalog_type_offline,
      type_online: dict.catalog_type_online,
      search_ph: dict.catalog_search_courses_ph,
      empty_title: isLectures ? 'درس یا نشستی با این مشخصات پیدا نشد' : 'دوره‌ای با این مشخصات پیدا نشد',
      empty_desc: 'لطفاً عبارات جستجو یا فیلترهای دیگر را امتحان کنید.',
      mobile_filter_btn: dict.catalog_filter_mobile_btn,
      sort_label: dict.catalog_sort_label,
      sort_default: dict.catalog_sort_default,
      sort_newest: dict.catalog_sort_newest,
      sort_popular: dict.catalog_sort_popular,
      view_grid: dict.catalog_view_grid,
      total_count_label: isLectures ? dict.lectures_count_suffix : dict.catalog_total_courses_count,
      clear_all: dict.catalog_filter_clear_all,
      free_badge: 'رایگان',
      active_filters_label: dict.catalog_active_filters_label,
      discipline_prefix: dict.catalog_filter_discipline_prefix,
      type_prefix: dict.catalog_filter_type_prefix,
    };
  }, [currentLang, dict, isLectures]);

  // Deduplicated unique courses strictly scoped to this route's content_kind
  const uniqueCourses = useMemo(() => {
    const all = Object.values(courses);
    const seen = new Set<string>();
    return all.filter((c) => {
      if (!c?.id || seen.has(c.id)) return false;
      seen.add(c.id);
      if (isLectures) {
        return c.content_kind !== 'studio_course';
      }
      return c.content_kind === 'studio_course';
    });
  }, [courses, isLectures]);

  // Filter & Search Logic
  const filteredCourses = useMemo(() => {
    return uniqueCourses.filter((c) => {
      const loc = getLocalizedCourse(c, currentLang);
      const title = (loc?.title || c.title_fa || '').toLowerCase();
      const desc = (loc?.desc || c.desc_fa || '').toLowerCase();
      const q = searchQuery.toLowerCase().trim();

      const matchesSearch = !q || title.includes(q) || desc.includes(q);
      const matchesType = selectedType === 'all' || c.course_type === selectedType;
      const matchesSubject = matchesDiscipline(c.subject, selectedSubject, categories);

      const isFreeCourse =
        parseNumericPrice(c.price_fa) === 0 ||
        (c.price_fa && c.price_fa.includes('رایگان')) ||
        (c.price_en && c.price_en.toLowerCase().includes('free'));
      const matchesFree = !onlyFree || isFreeCourse;

      return matchesSearch && matchesType && matchesSubject && matchesFree;
    });
  }, [uniqueCourses, currentLang, searchQuery, selectedType, selectedSubject, onlyFree, categories]);

  // Sorting Logic
  const sortedCourses = useMemo(() => {
    const list = [...filteredCourses];
    if (sortBy === 'newest') {
      return list.reverse();
    }
    if (sortBy === 'popular') {
      return list.sort((a, b) => (b.chapters?.length || 0) - (a.chapters?.length || 0));
    }
    return list;
  }, [filteredCourses, sortBy]);

  const totalPages = Math.max(1, Math.ceil(sortedCourses.length / COURSES_PER_PAGE));

  // Paginated visible list (9 items per page)
  const displayedCourses = useMemo(() => {
    const startIndex = (currentPage - 1) * COURSES_PER_PAGE;
    return sortedCourses.slice(startIndex, startIndex + COURSES_PER_PAGE);
  }, [sortedCourses, currentPage]);

  const handlePageChange = (page: number) => {
    if (page < 1 || page > totalPages || page === currentPage) return;
    triggerTactileHaptic('tick');
    setCurrentPage(page);
    const catalogEl = document.getElementById('courses-catalog-main');
    if (catalogEl) {
      catalogEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } else {
      window.scrollTo({ top: 250, behavior: 'smooth' });
    }
  };

  const getPageNumbers = () => {
    const pages: (number | string)[] = [];
    if (totalPages <= 7) {
      for (let i = 1; i <= totalPages; i++) pages.push(i);
    } else {
      pages.push(1);
      if (currentPage > 3) pages.push('ellipsis-start');
      const start = Math.max(2, currentPage - 1);
      const end = Math.min(totalPages - 1, currentPage + 1);
      for (let i = start; i <= end; i++) pages.push(i);
      if (currentPage < totalPages - 2) pages.push('ellipsis-end');
      pages.push(totalPages);
    }
    return pages;
  };

  const getCategoryDisplayName = (subjectName: string) => {
    const cat = categories.find(
      (c) =>
        c.name === subjectName ||
        c.name_en === subjectName ||
        c.name_ar === subjectName ||
        c.slug === subjectName
    );
    if (!cat) return subjectName;
    if (currentLang === 'en' && cat.name_en) return cat.name_en;
    if (currentLang === 'ar' && cat.name_ar) return cat.name_ar;
    return cat.name;
  };

  const activeFiltersCount =
    (selectedSubject !== 'all' ? 1 : 0) +
    (selectedType !== 'all' ? 1 : 0) +
    (onlyFree ? 1 : 0) +
    (searchQuery.trim() ? 1 : 0);

  const hasActiveFilters = activeFiltersCount > 0;

  const handleClearAllFilters = () => {
    setSelectedSubject('all');
    setSelectedType('all');
    setOnlyFree(false);
    setSearchQuery('');
    setSortBy('default');
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#F7F4EF] dark:bg-[#1F1A17] text-zinc-900 dark:text-zinc-100 transition-colors pb-12">
      <Navbar cartCount={cartItems.length} onOpenCart={openCart} />

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6 flex-1 w-full text-start">
        {/* Page Header */}
        <div className="space-y-3 border-b border-[#E6DFD5] dark:border-[#24262D] pb-5">
          <div className="flex items-center justify-between flex-wrap gap-3">
            <div className="flex items-center gap-2 text-[13px] text-zinc-500">
              <Link href={localizeHref('/')} className="hover:text-zinc-800 dark:hover:text-zinc-200">
                {t.breadcrumb_home}
              </Link>
              <span>/</span>
              <span className="text-[#B85D36] dark:text-[#E08A63] font-bold">{t.breadcrumb_current}</span>
            </div>

            <Link
              href={localizeHref(t.siblingHref)}
              className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] hover:border-[#B85D36] text-[13px] font-bold text-[#B85D36] dark:text-[#E08A63] transition shadow-2xs"
            >
              {isLectures ? <BookOpen className="w-3.5 h-3.5" /> : <Headphones className="w-3.5 h-3.5" />}
              <span>{t.siblingLabel}</span>
              {currentLang === 'en' ? (
                <ArrowRight className="w-3.5 h-3.5" />
              ) : (
                <ArrowLeft className="w-3.5 h-3.5" />
              )}
            </Link>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div>
              <h1 className="text-2xl sm:text-3xl font-bold text-zinc-900 dark:text-zinc-50 leading-snug">
                {t.page_title}
              </h1>
              <p className="text-sm sm:text-base text-zinc-600 dark:text-zinc-400 max-w-2xl leading-relaxed mt-1.5">
                {t.page_subtitle}
              </p>
            </div>

            <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] text-[13px] font-bold text-[#B85D36] dark:text-[#E08A63] shadow-xs shrink-0 self-start sm:self-auto">
              <span className="w-2 h-2 rounded-full bg-[#B85D36] dark:bg-[#E08A63]" />
              <span>
                {toLocaleDigits(sortedCourses.length, currentLang)} {t.total_count_label}
              </span>
            </div>
          </div>
        </div>

        {/* Control Bar (Search, Mobile Filter Trigger, Sort) */}
        <div className="flex flex-wrap items-center justify-between gap-3 p-3 bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] rounded-2xl shadow-xs">
          <div className="relative flex-1 min-w-[200px] sm:max-w-xs">
            <Search className="w-4 h-4 text-zinc-400 absolute start-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder={t.search_ph}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full ps-9 pe-8 py-2.5 rounded-xl bg-zinc-50 dark:bg-[#1C1E22] border border-zinc-200 dark:border-zinc-800 text-sm outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] transition"
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery('')}
                aria-label="پاک کردن جستجو"
                title="پاک کردن جستجو"
                className="absolute end-2.5 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 p-0.5 cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
          </div>

          <div className="flex items-center gap-2 ms-auto">
            <button
              onClick={() => {
                triggerTactileHaptic('tick');
                setIsMobileFilterOpen(true);
              }}
              className="lg:hidden flex items-center gap-2 px-3.5 py-2 rounded-xl bg-zinc-100 dark:bg-[#1C1E22] hover:bg-zinc-200 dark:hover:bg-zinc-800 text-[13px] font-medium text-zinc-800 dark:text-zinc-200 border border-zinc-200 dark:border-zinc-800 transition cursor-pointer"
            >
              <SlidersHorizontal className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
              <span>{t.mobile_filter_btn}</span>
              {activeFiltersCount > 0 && (
                <span className="w-5 h-5 rounded-full bg-[#B85D36] dark:bg-[#E08A63] text-white text-xs font-num flex items-center justify-center">
                  {toLocaleDigits(activeFiltersCount, currentLang)}
                </span>
              )}
            </button>

            <div className="hidden sm:flex items-center gap-1 p-1 bg-zinc-50 dark:bg-[#1C1E22] border border-zinc-200 dark:border-zinc-800 rounded-xl text-[13px]">
              <span className="text-xs text-zinc-500 px-2">{t.sort_label}</span>
              {[
                { id: 'default', label: t.sort_default },
                { id: 'newest', label: t.sort_newest },
                { id: 'popular', label: t.sort_popular },
              ].map((opt) => (
                <button
                  key={opt.id}
                  onClick={() => {
                    triggerTactileHaptic('tick');
                    setSortBy(opt.id);
                  }}
                  className={`px-3 py-1.5 rounded-lg transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 ease-out font-medium cursor-pointer active:scale-95 ${
                    sortBy === opt.id
                      ? 'bg-white dark:bg-[#181614] text-[#B85D36] dark:text-[#E08A63] shadow-xs font-bold'
                      : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-200'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <div className="flex items-center p-1 bg-zinc-50 dark:bg-[#1C1E22] border border-zinc-200 dark:border-zinc-800 rounded-xl">
              <div
                title={t.view_grid}
                className="p-1.5 rounded-lg bg-white dark:bg-[#181614] text-[#B85D36] dark:text-[#E08A63] shadow-xs cursor-default flex items-center justify-center"
              >
                <LayoutGrid className="w-4 h-4" />
              </div>
            </div>
          </div>
        </div>

        {/* Active Filter Chips */}
        {hasActiveFilters && (
          <div className="flex flex-wrap items-center gap-2 pt-1 text-[13px]">
            <span className="text-zinc-500 text-xs">{t.active_filters_label}</span>

            {selectedSubject !== 'all' && (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/20 dark:border-[#E08A63]/30">
                <span>{t.discipline_prefix} {getCategoryDisplayName(selectedSubject)}</span>
                <button onClick={() => setSelectedSubject('all')} className="hover:opacity-75 cursor-pointer">
                  <X className="w-3 h-3" />
                </button>
              </span>
            )}

            {selectedType !== 'all' && (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/20 dark:border-[#E08A63]/30">
                <span>
                  {t.type_prefix} {selectedType === 'offline' ? t.type_offline : t.type_online}
                </span>
                <button onClick={() => setSelectedType('all')} className="hover:opacity-75 cursor-pointer">
                  <X className="w-3 h-3" />
                </button>
              </span>
            )}

            {onlyFree && (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/20 dark:border-[#E08A63]/30">
                <span>{t.free_badge}</span>
                <button onClick={() => setOnlyFree(false)} className="hover:opacity-75 cursor-pointer">
                  <X className="w-3 h-3" />
                </button>
              </span>
            )}

            {searchQuery && (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-zinc-200 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300">
                <span>«{searchQuery}»</span>
                <button onClick={() => setSearchQuery('')} className="hover:opacity-75 cursor-pointer">
                  <X className="w-3 h-3" />
                </button>
              </span>
            )}

            <button
              onClick={handleClearAllFilters}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-bold text-[#B85D36] dark:text-[#E08A63] hover:bg-[#FBF0EB] dark:hover:bg-[#211E1B] transition-colors cursor-pointer ms-2"
            >
              <RotateCcw className="w-3 h-3" />
              <span>{t.clear_all}</span>
            </button>
          </div>
        )}

        {/* 2-Column Responsive Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start pt-2">
          <div id="courses-catalog-main" className="lg:col-span-8 xl:col-span-9 space-y-8 scroll-mt-24">
            {displayedCourses.length > 0 ? (
              <>
                <AnimatePresence mode="popLayout" initial={false}>
                  <motion.div
                    key={`catalog-grid-${mode}-${selectedSubject}-${selectedType}-${onlyFree}-${sortBy}-${searchQuery}-${currentPage}`}
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -4 }}
                    transition={{ duration: 0.16, ease: [0.22, 1, 0.36, 1] }}
                    className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-5 items-stretch"
                  >
                    {displayedCourses.map((c, idx) => {
                      const isCurrentPlaying = isPlaying && currentCourse?.id === c.id;
                      return (
                        <motion.div
                          key={c.id}
                          initial={{ opacity: 0, y: 8 }}
                          animate={{ opacity: 1, y: 0 }}
                          transition={{ duration: 0.18, delay: Math.min(idx, 5) * 0.025, ease: [0.22, 1, 0.36, 1] }}
                          className="h-full"
                        >
                          <CourseCard
                            course={c}
                            index={idx + (currentPage - 1) * COURSES_PER_PAGE}
                            isPlaying={isCurrentPlaying}
                          />
                        </motion.div>
                      );
                    })}
                  </motion.div>
                </AnimatePresence>

                {totalPages > 1 && (
                  <nav
                    role="navigation"
                    aria-label="صفحات فهرست"
                    className="pt-8 flex flex-col items-center justify-center space-y-3"
                  >
                    <div className="flex items-center justify-center gap-1.5 flex-wrap">
                      <button
                        type="button"
                        onClick={() => handlePageChange(currentPage - 1)}
                        disabled={currentPage === 1}
                        className="px-3.5 py-2 rounded-xl text-[13px] font-bold border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#181614] text-zinc-700 dark:text-zinc-300 hover:border-[#B85D36] dark:hover:border-[#E08A63] hover:text-[#B85D36] dark:hover:text-[#E08A63] disabled:opacity-30 disabled:pointer-events-none transition flex items-center gap-1 shadow-xs cursor-pointer select-none"
                        aria-label={dict.reader_btn_prev || 'صفحه قبل'}
                      >
                        {currentLang === 'en' ? (
                          <ChevronLeft className="w-4 h-4" />
                        ) : (
                          <ChevronRight className="w-4 h-4" />
                        )}
                        <span>{dict.reader_btn_prev || 'صفحه قبل'}</span>
                      </button>

                      {getPageNumbers().map((item, index) => {
                        if (typeof item === 'string') {
                          return (
                            <span
                              key={`ellipsis-${index}`}
                              className="w-8 h-9 flex items-center justify-center text-zinc-400 text-sm select-none"
                            >
                              …
                            </span>
                          );
                        }

                        const isCurrent = item === currentPage;
                        return (
                          <button
                            key={`page-${item}`}
                            type="button"
                            onClick={() => handlePageChange(item)}
                            aria-current={isCurrent ? 'page' : undefined}
                            className={`min-w-9 h-9 px-2.5 rounded-xl text-[13px] font-bold font-num tabular-nums transition flex items-center justify-center cursor-pointer select-none ${
                              isCurrent
                                ? 'bg-[#B85D36] text-white dark:bg-[#E08A63] dark:text-[#1F1A17] shadow-sm ring-1 ring-[#B85D36]/30'
                                : 'border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#181614] text-zinc-700 dark:text-zinc-300 hover:border-[#B85D36] dark:hover:border-[#E08A63] hover:text-[#B85D36] dark:hover:text-[#E08A63] shadow-xs'
                            }`}
                          >
                            {toLocaleDigits(item, currentLang)}
                          </button>
                        );
                      })}

                      <button
                        type="button"
                        onClick={() => handlePageChange(currentPage + 1)}
                        disabled={currentPage === totalPages}
                        className="px-3.5 py-2 rounded-xl text-[13px] font-bold border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#181614] text-zinc-700 dark:text-zinc-300 hover:border-[#B85D36] dark:hover:border-[#E08A63] hover:text-[#B85D36] dark:hover:text-[#E08A63] disabled:opacity-30 disabled:pointer-events-none transition flex items-center gap-1 shadow-xs cursor-pointer select-none"
                        aria-label={dict.reader_btn_next || 'صفحه بعد'}
                      >
                        <span>{dict.reader_btn_next || 'صفحه بعد'}</span>
                        {currentLang === 'en' ? (
                          <ChevronRight className="w-4 h-4" />
                        ) : (
                          <ChevronLeft className="w-4 h-4" />
                        )}
                      </button>
                    </div>

                    <p className="text-[13px] text-zinc-500 dark:text-zinc-400 font-num tabular-nums text-center">
                      {dict.reader_page} {toLocaleDigits(currentPage, currentLang)} {dict.reader_of}{' '}
                      {toLocaleDigits(totalPages, currentLang)}
                    </p>
                  </nav>
                )}
              </>
            ) : !isLectures && uniqueCourses.length === 0 ? (
              <div className="bg-white dark:bg-[#181614] border border-zinc-200 dark:border-zinc-800 rounded-2xl p-12 text-center space-y-4">
                <div className="w-12 h-12 rounded-full bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center mx-auto">
                  <BookOpen className="w-6 h-6" />
                </div>
                <div className="space-y-1.5">
                  <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
                    {dict.courses_empty_no_studio_title}
                  </h3>
                  <p className="text-sm text-zinc-500 dark:text-zinc-400 max-w-md mx-auto">
                    {dict.courses_empty_no_studio_desc}
                  </p>
                </div>
                <Link
                  href={localizeHref('/lectures')}
                  className="px-5 py-2.5 rounded-xl bg-[#B85D36] dark:bg-[#E08A63] text-white text-[13px] font-bold transition shadow-xs inline-flex items-center gap-2 hover:bg-[#9E4B28]"
                >
                  <Headphones className="w-4 h-4" />
                  <span>{dict.courses_empty_go_lectures}</span>
                </Link>
              </div>
            ) : (
              <div className="bg-white dark:bg-[#181614] border border-zinc-200 dark:border-zinc-800 rounded-2xl p-12 text-center space-y-4">
                <div className="w-12 h-12 rounded-full bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center mx-auto">
                  <SlidersHorizontal className="w-6 h-6" />
                </div>
                <div className="space-y-1.5">
                  <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100">{t.empty_title}</h3>
                  <p className="text-sm text-zinc-500 dark:text-zinc-400 max-w-sm mx-auto">{t.empty_desc}</p>
                </div>
                <button
                  onClick={handleClearAllFilters}
                  className="px-4 py-2 rounded-xl bg-[#B85D36] dark:bg-[#E08A63] text-white text-[13px] font-bold transition shadow-xs cursor-pointer inline-flex items-center gap-1.5"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  <span>{t.clear_all}</span>
                </button>
              </div>
            )}
          </div>

          <div className="hidden lg:block lg:col-span-4 xl:col-span-3 sticky top-28">
            <CourseCatalogSidebar
              categories={categories}
              selectedSubject={selectedSubject}
              onSelectSubject={setSelectedSubject}
              selectedType={selectedType}
              onSelectType={setSelectedType}
              onlyFree={onlyFree}
              onToggleOnlyFree={setOnlyFree}
              courses={uniqueCourses}
              onClearFilters={handleClearAllFilters}
              hasActiveFilters={hasActiveFilters}
            />
          </div>
        </div>
      </main>

      <CourseCatalogMobileFilterDrawer
        isOpen={isMobileFilterOpen}
        onClose={() => setIsMobileFilterOpen(false)}
        categories={categories}
        selectedSubject={selectedSubject}
        onSelectSubject={setSelectedSubject}
        selectedType={selectedType}
        onSelectType={setSelectedType}
        onlyFree={onlyFree}
        onToggleOnlyFree={setOnlyFree}
        sortBy={sortBy}
        onSelectSortBy={setSortBy}
        courses={uniqueCourses}
        filteredCount={sortedCourses.length}
        onClearFilters={handleClearAllFilters}
        hasActiveFilters={hasActiveFilters}
      />

      <CartModal isOpen={isCartOpen} onClose={closeCart} items={cartItems} onRemoveItem={removeItem} />
    </div>
  );
}

export function CourseCatalogView({ mode }: CourseCatalogViewProps) {
  return (
    <Suspense fallback={<div className="p-8 text-center text-sm">در حال بارگذاری...</div>}>
      <CatalogContent mode={mode} />
    </Suspense>
  );
}
