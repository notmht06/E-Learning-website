'use client';

import React from 'react';
import Link from 'next/link';
import {
  Play,
  Headphones,
  BookOpen,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { getScholarName } from '@/lib/constants';
import { getLocalizedSubject } from '@/lib/localization';
import { COURSE_ID_ALIASES } from '@/lib/data';
import { triggerTactileHaptic } from '@/lib/haptics';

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
  const { toLocale, currentLang, dict, localizeHref } = useLanguage();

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

  const emptyTitle = dict.ui_no_enrolled_courses_found;

  const emptyDesc = dict.ui_browse_the_rational_sciences_catalog_t;

  const browseLabel = dict.ui_explore_course_catalog;

  const bannerTitle = dict.ui_enrolled_lectures_courses;

  const bannerSub = dict.ui_direct_access_to_verified_audio_lectur;

  return (
    <div className="space-y-6 text-start">
      <div className="bg-white dark:bg-[#141518] border border-zinc-200 dark:border-zinc-800 rounded-2xl p-5 shadow-xs flex items-center justify-between">
        <div>
          <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
            {bannerTitle}
          </h2>
          <p className="text-xs text-zinc-500">
            {bannerSub}
          </p>
        </div>
      </div>

      {enrolledList.length === 0 ? (
        <div className="bg-white dark:bg-[#141518] border border-zinc-200 dark:border-zinc-800 rounded-2xl p-10 shadow-xs text-center">
          <div className="w-12 h-12 rounded-full bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center text-zinc-400 mx-auto mb-3">
            <Headphones className="w-6 h-6" />
          </div>
          <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 mb-1">
            {emptyTitle}
          </h3>
          <p className="text-xs text-zinc-500 max-w-sm mx-auto mb-5">
            {emptyDesc}
          </p>
          <Link
            href={localizeHref('/courses')}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#1B3B6F] hover:bg-[#142D57] text-white text-xs font-medium shadow-xs transition"
          >
            <BookOpen className="w-4 h-4" />
            <span>{browseLabel}</span>
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {enrolledList.map((course) => {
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
                className="bg-white dark:bg-[#141518] border border-zinc-200 dark:border-zinc-800 rounded-2xl p-5 shadow-xs flex flex-col justify-between space-y-4 hover:border-[#1B3B6F]/40 hover:-translate-y-0.5 hover:shadow-md transition-all duration-200 group"
              >
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="px-3 py-0.5 rounded-full bg-[#1B3B6F]/10 text-[#1B3B6F] font-mono font-medium">
                      {getLocalizedSubject(course.subject, currentLang)}
                    </span>
                    <span className="text-zinc-400 font-mono text-[11px]">
                      {badgeType}
                    </span>
                  </div>

                  <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 group-hover:text-[#1B3B6F] dark:group-hover:text-[#6B94E8] transition-colors">
                    {courseTitle}
                  </h3>
                  <p className="text-xs text-zinc-500">
                    {instructorLabel}
                  </p>
                </div>

                <div className="pt-3 border-t border-zinc-100 dark:border-zinc-800/80 flex items-center justify-between">
                  <span className="text-xs font-mono text-zinc-400">
                    {sessionCountLabel}
                  </span>

                  <div className="flex items-center gap-2">
                    <Link
                      href={localizeHref(`/courses/${course.id}`)}
                      onClick={() => triggerTactileHaptic('tick')}
                      className="px-3 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-700 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition active:scale-95"
                    >
                      {syllabusBtnLabel}
                    </Link>
                    <Link
                      href={localizeHref(`/courses/${course.id}/learn`)}
                      onClick={() => triggerTactileHaptic('thump')}
                      className="px-4 py-2 rounded-xl bg-[#1B3B6F] hover:bg-[#142D57] text-white text-xs font-medium shadow-xs transition flex items-center gap-2 active:scale-95"
                    >
                      <Play className="w-3.5 h-3.5 fill-current translate-x-0.5" />
                      <span>{playBtnLabel}</span>
                    </Link>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
