'use client';

import React from 'react';
import Link from 'next/link';
import { Play, Headphones, BookOpen } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';

export interface OngoingCourseItem {
  id: string;
  title: string;
  subject: string;
  instructor?: string;
  currentChapterTitle: string;
  completedChapters: number;
  totalChapters: number;
  progressPercent: number; // 0 to 100
  courseType?: 'offline' | 'online';
  lastPlayedAt?: string;
}

export interface OngoingCoursesTableProps {
  courses: OngoingCourseItem[];
  onContinue?: (courseId: string) => void;
  className?: string;
}

export function OngoingCoursesTable({
  courses,
  onContinue,
  className = '',
}: OngoingCoursesTableProps) {
  const { toLocale, dict, currentLang, localizeHref } = useLanguage();

  const emptyText = dict.ui_no_enrolled_courses_found_in_your_work;

  const browseText = dict.ui_explore_course_catalog;

  return (
    <div className={`space-y-3 text-start ${className}`}>
      {/* Mobile Card List */}
      <div className="space-y-3 md:hidden">
        {courses.length === 0 ? (
          <div className="rounded-[20px] surface-card py-10 px-4 text-center">
            <div className="flex flex-col items-center justify-center space-y-3">
              <div className="w-10 h-10 rounded-full bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center text-zinc-400">
                <Headphones className="w-5 h-5" />
              </div>
              <p className="text-xs text-zinc-500 dark:text-zinc-400 font-medium max-w-sm">
                {emptyText}
              </p>
              <Link
                href={localizeHref('/courses')}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-medium shadow-xs transition"
              >
                <BookOpen className="w-3.5 h-3.5" />
                <span>{browseText}</span>
              </Link>
            </div>
          </div>
        ) : (
          courses.map((course) => {
            const percent = Math.min(Math.max(course.progressPercent, 0), 100);
            return (
              <div
                key={`card-${course.id}`}
                className="rounded-[20px] surface-card p-4 space-y-3"
              >
                <div className="space-y-1.5">
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="font-bold text-sm text-zinc-900 dark:text-zinc-100 leading-snug">
                      {course.title}
                    </h4>
                    <span className="px-2 py-0.5 rounded-md text-[10px] font-medium bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] shrink-0 whitespace-nowrap">
                      {course.subject}
                    </span>
                  </div>
                  <p className="text-[11px] text-zinc-500 dark:text-zinc-400">
                    مدرس: حجت الاسلام دکتر زنجیرزن حسینی
                  </p>
                </div>

                <div className="flex items-center justify-between gap-2 text-xs text-zinc-700 dark:text-zinc-300 bg-[#F7F4EF]/70 dark:bg-[#141210]/60 rounded-xl px-3 py-2">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <Headphones className="w-3.5 h-3.5 text-[#B85D36] shrink-0" />
                    <span className="truncate">{course.currentChapterTitle}</span>
                  </div>
                  <span className="text-[11px] text-zinc-400 font-num shrink-0 whitespace-nowrap">
                    {toLocale(course.completedChapters)} {dict.ongoing_session_of} {toLocale(course.totalChapters)} {dict.ongoing_session_unit}
                  </span>
                </div>

                <div className="flex items-center justify-between gap-3 pt-1">
                  <div className="flex items-center gap-2 flex-1 min-w-0">
                    <div className="flex-1 h-2 bg-zinc-100 dark:bg-zinc-800 rounded-full overflow-hidden">
                      <div
                        style={{ width: `${percent}%` }}
                        className="h-full bg-[#B85D36] dark:bg-[#E08A63] rounded-full transition duration-200"
                      />
                    </div>
                    <span className="font-num font-bold text-xs text-zinc-700 dark:text-zinc-300 tabular-nums shrink-0">
                      {toLocale(percent)}٪
                    </span>
                  </div>
                  <Link
                    href={localizeHref(`/courses/${course.id}/learn`)}
                    onClick={() => onContinue?.(course.id)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-medium shadow-xs transition cursor-pointer whitespace-nowrap active:scale-95 shrink-0"
                  >
                    <Play className="w-3 h-3 fill-current translate-x-0.5 shrink-0" />
                    <span>{currentLang === 'en' ? 'Listen' : 'گوش دادن'}</span>
                  </Link>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Desktop Table */}
      <div className="hidden md:block overflow-x-auto rounded-[20px] surface-card">
        <table className="w-full min-w-[680px] text-[13px] text-start border-collapse">
          <thead>
            <tr className="border-b border-[#E6DFD5]/80 dark:border-[#2A2622] bg-[#F7F4EF]/70 dark:bg-[#211E1B]/60 text-[#6E655F] dark:text-[#A89F96] text-xs">
              <th scope="col" className="py-3 px-4 font-medium text-start">
                {dict.th_course_title}
              </th>
              <th scope="col" className="py-3 px-4 font-medium text-start">
                {dict.th_current_lesson}
              </th>
              <th scope="col" className="py-3 px-4 font-medium text-start">
                {dict.th_progress}
              </th>
              <th scope="col" className="py-3 px-4 font-medium text-start hidden sm:table-cell">
                {dict.th_quality}
              </th>
              <th scope="col" className="py-3 px-4 font-medium text-end">
                {dict.th_actions}
              </th>
            </tr>
          </thead>

          <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
            {courses.length === 0 ? (
              <tr>
                <td colSpan={5} className="py-12 px-4 text-center">
                  <div className="flex flex-col items-center justify-center space-y-3">
                    <div className="w-10 h-10 rounded-full bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center text-zinc-400">
                      <Headphones className="w-5 h-5" />
                    </div>
                    <p className="text-xs text-zinc-500 dark:text-zinc-400 font-medium max-w-sm">
                      {emptyText}
                    </p>
                    <Link
                      href={localizeHref('/courses')}
                      className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-medium shadow-xs transition"
                    >
                      <BookOpen className="w-3.5 h-3.5" />
                      <span>{browseText}</span>
                    </Link>
                  </div>
                </td>
              </tr>
            ) : (
              courses.map((course) => {
                const percent = Math.min(Math.max(course.progressPercent, 0), 100);

                return (
                  <tr
                    key={course.id}
                    className="hover:bg-zinc-50/80 dark:hover:bg-zinc-900/40 transition-colors group"
                  >
                    <td className="py-3 px-4">
                      <div className="space-y-1">
                        <span className="font-bold text-zinc-900 dark:text-zinc-100 block">
                          {course.title}
                        </span>
                        <div className="flex flex-wrap items-center gap-2 text-[11px]">
                          <span className="px-2 py-0.5 rounded-md font-medium bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63]">
                            {course.subject}
                          </span>
                          <span className="text-zinc-500 dark:text-zinc-400">
                            مدرس: حجت الاسلام دکتر زنجیرزن حسینی
                          </span>
                        </div>
                      </div>
                    </td>

                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2 text-zinc-700 dark:text-zinc-300">
                        <Headphones className="w-3.5 h-3.5 text-zinc-400 shrink-0" />
                        <span className="truncate max-w-[180px]">
                          {course.currentChapterTitle}
                        </span>
                      </div>
                      <span className="text-[11px] text-zinc-400 font-num block mt-0.5">
                        {toLocale(course.completedChapters)} {dict.ongoing_session_of} {toLocale(course.totalChapters)} {dict.ongoing_session_unit}
                      </span>
                    </td>

                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2">
                        <div className="w-24 h-1.5 bg-zinc-100 dark:bg-zinc-800 rounded-full overflow-hidden shrink-0">
                          <div
                            style={{ width: `${percent}%` }}
                            className="h-full bg-[#B85D36] dark:bg-[#E08A63] rounded-full transition duration-200"
                          />
                        </div>
                        <span className="font-num font-bold text-xs text-zinc-700 dark:text-zinc-300 ps-1 tabular-nums">
                          {toLocale(percent)}٪
                        </span>
                      </div>
                    </td>

                    <td className="py-3 px-4 hidden sm:table-cell whitespace-nowrap">
                      <span className="inline-block text-xs text-[#6E655F] dark:text-[#A89F96] px-2.5 py-1 rounded-lg bg-[#EFECE5] dark:bg-[#211E1B] whitespace-nowrap">
                        {dict.ongoing_audio_badge}
                      </span>
                    </td>

                    <td className="py-3 px-4 text-end whitespace-nowrap">
                      <Link
                        href={localizeHref(`/courses/${course.id}/learn`)}
                        onClick={() => onContinue?.(course.id)}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-medium shadow-xs transition cursor-pointer whitespace-nowrap active:scale-95"
                      >
                        <Play className="w-3 h-3 fill-current translate-x-0.5 shrink-0" />
                        <span>{currentLang === 'en' ? 'Listen' : 'گوش دادن'}</span>
                      </Link>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
