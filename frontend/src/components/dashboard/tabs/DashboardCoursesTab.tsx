'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { motion, useReducedMotion } from 'motion/react';
import {
  Play,
  Headphones,
  BookOpen,
  Layers,
  Radio,
  Bookmark,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { useBookmarks } from '@/hooks/useBookmarks';
import { getScholarName } from '@/lib/constants';
import { getLocalizedSubject } from '@/lib/localization';
import { COURSE_ID_ALIASES } from '@/lib/data';
import { triggerTactileHaptic } from '@/lib/haptics';
import { DiscreteTabs } from '@/components/ui/DiscreteTabs';

function getCanonicalCourseId(id: string): string {
  return COURSE_ID_ALIASES[id] || id;
}

function isCourseEnrolled(courseId: string, enrolledIds: string[]): boolean {
  const canonical = getCanonicalCourseId(courseId);
  return enrolledIds.some(id => getCanonicalCourseId(id) === canonical || id === courseId);
}

export function DashboardCoursesTab() {
  const { user } = useAuth();
  const { courses } = useData();
  const { bookmarks } = useBookmarks();
  const { toLocale, currentLang, dict, localizeHref } = useLanguage();
  const [courseFilter, setCourseFilter] = useState<'all' | 'offline' | 'online' | 'saved'>('all');
  const reduceMotion = useReducedMotion() ?? false;

  const enrolledCourseIds = user?.enrolledCourseIds || [];
  const allCourses = Object.values(courses);
  const seenCanonical = new Set<string>();
  const enrolledList = allCourses.filter((c) => {
    const canonical = getCanonicalCourseId(c.id);
    if (seenCanonical.has(canonical)) return false;
    if (isCourseEnrolled(c.id, enrolledCourseIds)) {
      seenCanonical.add(canonical);
      return true;
    }
    return false;
  });

  const savedList = allCourses.filter(
    (c) => bookmarks.includes(c.id) || bookmarks.includes(getCanonicalCourseId(c.id))
  );

  const filteredList =
    courseFilter === 'saved'
      ? savedList
      : enrolledList.filter((c) => {
          if (courseFilter === 'all') return true;
          if (courseFilter === 'online') return c.course_type === 'online';
          return c.course_type !== 'online';
        });

  const filterTabs = [
    { id: 'all', label: currentLang === 'en' ? 'All Courses' : currentLang === 'ar' ? 'جميع الدورات' : 'همه دوره‌ها', icon: Layers },
    { id: 'offline', label: dict.ui_recorded_curriculum || 'دوره‌های ضبط‌شده', icon: Headphones },
    { id: 'online', label: dict.ui_online_workshop || 'دوره‌های آنلاین', icon: Radio },
    { id: 'saved', label: currentLang === 'en' ? 'Saved' : 'ذخیره‌شده‌ها', icon: Bookmark },
  ];

  const emptyTitle = dict.ui_no_enrolled_courses_found;

  const emptyDesc = dict.ui_browse_the_rational_sciences_catalog_t;

  const browseLabel = dict.ui_explore_course_catalog;

  const bannerTitle = dict.ui_enrolled_lectures_courses;

  const bannerSub = dict.ui_direct_access_to_verified_audio_lectur;

  return (
    <div className="space-y-6 text-start">
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            {bannerTitle}
          </h2>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-0.5">
            {bannerSub}
          </p>
        </div>
        {(enrolledList.length > 0 || savedList.length > 0) && (
          <DiscreteTabs
            items={filterTabs}
            value={courseFilter}
            onChange={(id) => setCourseFilter(id as 'all' | 'offline' | 'online' | 'saved')}
            ariaLabel={currentLang === 'en' ? 'Filter enrolled courses' : 'فیلتر دوره‌های من'}
          />
        )}
      </div>

      <motion.div
        key={courseFilter}
        initial={reduceMotion ? false : { opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
      >
      {filteredList.length === 0 ? (
        <div className="surface-card rounded-[20px] p-10 text-center">
          <div className="w-12 h-12 rounded-full surface-inset flex items-center justify-center text-[#8C827A] mx-auto mb-3">
            <Headphones className="w-6 h-6" />
          </div>
          <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] mb-1">
            {emptyTitle}
          </h3>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] max-w-sm mx-auto mb-5 leading-relaxed">
            {emptyDesc}
          </p>
          <Link
            href={localizeHref('/courses')}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-medium shadow-xs transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
          >
            <BookOpen className="w-4 h-4" />
            <span>{browseLabel}</span>
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredList.map((course) => {
            const courseTitle = currentLang === 'en' && course.title_en
              ? course.title_en
              : (currentLang === 'ar' && course.title_ar ? course.title_ar : course.title_fa);

            const badgeType = course.course_type === 'online'
              ? (dict.ui_online_workshop)
              : (dict.ui_recorded_curriculum);

            const instructorLabel = currentLang === 'en'
              ? `Instructor: ${getScholarName('en')}`
              : currentLang === 'ar'
              ? `المدرس: ${getScholarName('ar')}`
              : `مدرس: ${getScholarName('fa')}`;

            const sessionCountLabel = currentLang === 'en'
              ? `${toLocale(course.chapters?.length || 12)} Audio Sessions`
              : currentLang === 'ar'
              ? `${toLocale(course.chapters?.length || 12)} جلسات صوتية`
              : `${toLocale(course.chapters?.length || 12)} جلسه صوت`;

            const syllabusBtnLabel = dict.ui_syllabus;

            const playBtnLabel = dict.ui_play_sessions;

            return (
              <div
                key={course.id}
                className="surface-card-interactive rounded-[20px] p-5 sm:p-6 flex flex-col justify-between space-y-4 group"
              >
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="px-3 py-0.5 rounded-full bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] font-medium">
                      {getLocalizedSubject(course.subject, currentLang)}
                    </span>
                    <span className="text-[#8C827A] dark:text-[#A89F96] text-[11px]">
                      {badgeType}
                    </span>
                  </div>

                  <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] group-hover:text-[#B85D36] dark:group-hover:text-[#E08A63] transition-colors">
                    {courseTitle}
                  </h3>
                  <p className="text-xs text-[#6E655F] dark:text-[#A89F96]">
                    {instructorLabel}
                  </p>
                </div>

                <div className="pt-3 border-t border-[#E6DFD5]/60 dark:border-[#2A2622] flex items-center justify-between">
                  <span className="text-xs font-num tabular-nums text-[#8C827A] dark:text-[#A89F96]">
                    {sessionCountLabel}
                  </span>

                  <div className="flex items-center gap-2">
                    <Link
                      href={localizeHref(`/courses/${course.id}`)}
                      onClick={() => triggerTactileHaptic('tick')}
                      className="px-3 py-2 rounded-xl surface-inset text-xs text-[#1F1A17] dark:text-[#FAF7F2] hover:bg-[#E6DFD5]/60 dark:hover:bg-[#2A2622] transition active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/40"
                    >
                      {syllabusBtnLabel}
                    </Link>
                    <Link
                      href={localizeHref(`/courses/${course.id}/learn`)}
                      onClick={() => triggerTactileHaptic('thump')}
                      aria-label={playBtnLabel}
                      title={playBtnLabel}
                      className="w-9 h-9 rounded-full bg-[#B85D36] hover:bg-[#9E4B28] text-white shadow-xs transition flex items-center justify-center active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50 shrink-0"
                    >
                      <Play className="w-4 h-4 fill-current" />
                    </Link>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
      </motion.div>
    </div>
  );
}
