'use client';

import React, { useState, useEffect, use } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowLeft, ShieldCheck, Radio, ChevronRight, ChevronLeft, CheckCircle2 } from 'lucide-react';
import { Navbar } from '@/components/Navbar';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { useAuth } from '@/context/AuthContext';
import { coursesDatabase, toLocaleDigits } from '@/lib/data';
import { AudioVideoPlayerEngine } from '@/components/learn/AudioVideoPlayerEngine';
import { CoursePlaylistSidebar } from '@/components/course/CoursePlaylistSidebar';
import { LessonWorkspaceTabs } from '@/components/learn/LessonWorkspaceTabs';
import { Skeleton, SkeletonRow } from '@/components/ui/Skeleton';
import { apiClient } from '@/services/apiClient';
import { SCHOLAR_NAME, getScholarName } from '@/lib/constants';
import { getLocalizedChapterTitle, getLocalizedSubject } from '@/lib/localization';

export default function CourseLearnTheaterPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const router = useRouter();
  const resolvedParams = use(params);
  const courseId = resolvedParams.id || 'course-mantiq-mabadi';
  const { courses } = useData();
  const { dict, currentLang, localizeHref } = useLanguage();
  const { user, isAuthenticated, isLoading } = useAuth();

  const course =
    courses[courseId] ||
    coursesDatabase[courseId] ||
    courses['course-mantiq-mabadi'] ||
    Object.values(coursesDatabase)[0];

  const isEnrolled =
    !!user && (user.role === 'ADMIN' || user.enrolledCourseIds.includes(course.id));

  const [activeChapterIndex, setActiveChapterIndex] = useState(0);
  const [completedChapters, setCompletedChapters] = useState<number[]>([]);
  const [chapterPositions, setChapterPositions] = useState<Record<number, number>>({});

  // Auth guard: Enforce login even for free preview sessions
  useEffect(() => {
    if (!isLoading && (!isAuthenticated || !user)) {
      const chapterQuery = activeChapterIndex > 0 ? `?chapter=${activeChapterIndex}` : '';
      router.replace(
        localizeHref(`/login?redirect=${encodeURIComponent(`/courses/${courseId}/learn${chapterQuery}`)}`)
      );
    }
  }, [isLoading, isAuthenticated, user, router, courseId, activeChapterIndex, localizeHref]);

  // Support ?chapter=X deep linking from syllabus or preview buttons
  useEffect(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const chParam = params.get('chapter');
      if (chParam !== null) {
        const idx = parseInt(chParam, 10);
        if (!isNaN(idx) && idx >= 0 && idx < (course.chapters?.length || 1)) {
          setActiveChapterIndex(idx);
        }
      }
    }
  }, [course.chapters?.length]);

  // Hydrate saved progress from backend database on mount
  useEffect(() => {
    let mounted = true;
    if (!user) return;
    apiClient.courses
      .getProgress(course.id)
      .then((res) => {
        if (!mounted || !res) return;
        if (Array.isArray(res.completed_chapter_ids)) {
          setCompletedChapters(res.completed_chapter_ids);
        }
        if (Array.isArray(res.items)) {
          const posMap: Record<number, number> = {};
          res.items.forEach((item) => {
            posMap[item.chapter_id] = item.last_pos_sec || 0;
          });
          setChapterPositions(posMap);
        }
      })
      .catch((err) => { console.warn('Failed to load course progress:', err); });

    return () => {
      mounted = false;
    };
  }, [user, course.id]);

  const activeChapter = course.chapters?.[activeChapterIndex] ||
    course.chapters?.[0] || {
      id: 1,
      title_fa: 'جلسه نخست: تمهید و مدخل',
      duration: '۴۵:۰۰',
      audioUrl: '/audio/sample_lecture.wav',
    };

  const courseTitle =
    currentLang === 'ar'
      ? course.title_ar || course.title_fa
      : currentLang === 'en'
      ? course.title_en || course.title_fa
      : course.title_fa;

  const chapterTitle = getLocalizedChapterTitle(activeChapter, currentLang);
  const locPrice =
    currentLang === 'ar'
      ? course.price_ar || course.price_fa
      : currentLang === 'en'
      ? course.price_en || course.price_fa
      : course.price_fa;
  const isFree = course.price_fa?.includes('رایگان') || course.price_fa === '0' || !course.price_fa;
  const isChapterPreview = !!activeChapter.isFreePreview || activeChapterIndex === 0 || isFree;
  const isChapterLocked = !isEnrolled && !isChapterPreview;
  const isChapterCompleted = completedChapters.includes(activeChapter.id);

  const handleToggleChapterComplete = () => {
    const chId = activeChapter.id;
    setCompletedChapters((prev) => {
      const isCurrentlyDone = prev.includes(chId);
      const updated = isCurrentlyDone
        ? prev.filter((id) => id !== chId)
        : [...prev, chId];

      if (user) {
        apiClient.courses
          .syncProgress(course.id, chId, isCurrentlyDone ? 0 : 100, isCurrentlyDone ? 0 : 2700)
          .catch((err) => console.warn('Failed to sync chapter completion toggle:', err));
      }
      return updated;
    });
  };

  if (isLoading || !isAuthenticated || !user) {
    return (
      <div className="min-h-screen flex flex-col bg-[#FFFFFF] dark:bg-[#0C0D0E] text-zinc-900 dark:text-zinc-100 transition-colors pb-8">
        <Navbar />
        <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6 w-full text-start">
          {/* Breadcrumb Skeleton */}
          <div className="flex items-center gap-2">
            <Skeleton className="h-4 w-28 rounded-md" />
            <span className="text-zinc-400">/</span>
            <Skeleton className="h-4 w-44 rounded-md" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            {/* Player Main Area Skeleton (16:9 ratio) */}
            <div className="lg:col-span-8 space-y-5">
              <Skeleton className="w-full aspect-video rounded-2xl" />
              <div className="space-y-2">
                <Skeleton className="h-6 w-2/3 rounded-lg" />
                <Skeleton className="h-4 w-1/3 rounded-md" />
              </div>
            </div>

            {/* Playlist Sidebar Skeleton */}
            <div className="lg:col-span-4 space-y-3">
              <div className="p-4 rounded-2xl border border-stone-200/80 dark:border-stone-800 bg-white dark:bg-[#141518] space-y-4">
                <Skeleton className="h-5 w-1/2 rounded-md" />
                <div className="space-y-3 pt-2">
                  <SkeletonRow />
                  <SkeletonRow />
                  <SkeletonRow />
                  <SkeletonRow />
                  <SkeletonRow />
                </div>
              </div>
            </div>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#FFFFFF] dark:bg-[#0C0D0E] text-[#0C0D0E] dark:text-[#FFFFFF] transition-colors pb-8">
      <Navbar />

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6 w-full text-start">
        {/* Breadcrumb Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#E5E7EB] dark:border-[#22242A] pb-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-xs font-mono text-zinc-400">
              <Link href={localizeHref('/courses')} className="hover:text-zinc-700 dark:hover:text-zinc-200">
                {dict.learn_breadcrumb_courses || dict.nav_lectures}
              </Link>
              <span>/</span>
              <span className="text-[#1B3B6F] dark:text-[#6B94E8]">
                {getLocalizedSubject(course.subject, currentLang)}
              </span>
            </div>
            <h1 className="text-xl sm:text-2xl font-bold text-[#0C0D0E] dark:text-[#FFFFFF]">
              {courseTitle}
            </h1>
            <p className="text-xs text-zinc-500">
              {dict.learn_instructor_prefix || dict.course_instructor_label}{' '}
              {dict.scholar_name || getScholarName(currentLang)}
            </p>
          </div>

          <Link
            href={localizeHref(`/courses/${course.id}`)}
            className="px-4 py-2 rounded-xl border border-[#E5E7EB] dark:border-[#22242A] text-xs font-bold text-zinc-700 dark:text-zinc-300 hover:border-[#1B3B6F] transition flex items-center gap-2 self-start sm:self-auto"
          >
            <ArrowLeft className="w-3.5 h-3.5 rtl:rotate-0 ltr:rotate-180" />
            <span>{dict.learn_view_course_intro}</span>
          </Link>
        </div>

        {/* 2-Column Grid: Player + Playlist */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Main Media & Interaction Column (8 Cols) */}
          <div className="lg:col-span-8 space-y-6">
            {course.course_type === 'online' && (
              <div className="p-4 sm:p-5 rounded-2xl bg-white dark:bg-[#141518] border border-[#E5E7EB] dark:border-[#22242A] space-y-3 shadow-xs">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-[#1B3B6F]" />
                      <span className="text-xs font-bold text-[#1B3B6F] dark:text-[#6B94E8]">
                        {dict.ui_live_online_session_gateway}
                      </span>
                    </div>
                    <p className="text-xs text-zinc-600 dark:text-zinc-300">
                      {course.schedule
                        ? `زمان برگزاری: ${course.schedule}`
                        : 'طبق تقویم آموزشی هفتگی'}
                    </p>
                  </div>

                  {course.skyroomUrl ? (
                    <a
                      href={course.skyroomUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="px-5 py-2.5 rounded-xl bg-[#1B3B6F] hover:bg-[#142D57] text-[#FFFFFF] font-bold text-xs shadow-xs transition flex items-center justify-center gap-2 cursor-pointer self-start sm:self-auto"
                    >
                      <Radio className="w-4 h-4 text-[#D4A15E]" />
                      <span>
                        {dict.ui_join_live_skyroom_class}
                      </span>
                    </a>
                  ) : null}
                </div>
              </div>
            )}

            <AudioVideoPlayerEngine
              courseId={course.id}
              chapterId={activeChapter.id}
              courseTitle={courseTitle}
              chapterTitle={chapterTitle}
              instructorName={dict.scholar_name || SCHOLAR_NAME}
              audioUrl={activeChapter.audioUrl || course.sampleAudioUrl}
              videoUrl={activeChapter.videoUrl}
              initialPositionSec={chapterPositions[activeChapter.id] || 0}
              isLocked={isChapterLocked}
              isCompleted={isChapterCompleted}
              price={locPrice}
              isFree={isFree}
              onToggleComplete={handleToggleChapterComplete}
              onProgressSync={(chId, pct, sec) => {
                setChapterPositions((prev) => ({ ...prev, [chId]: sec }));
                if (pct >= 70 && !completedChapters.includes(chId)) {
                  setCompletedChapters((prev) => [...prev, chId]);
                }
              }}
              onChapterComplete={() => {
                if (!completedChapters.includes(activeChapter.id)) {
                  setCompletedChapters((prev) => [...prev, activeChapter.id]);
                }
              }}
            />

            {/* Lesson Navigation & Completion Action Bar */}
            <div className="p-3.5 sm:p-4 rounded-2xl bg-white dark:bg-[#141518] border border-[#E5E7EB] dark:border-[#22242A] flex flex-wrap items-center justify-between gap-3 shadow-xs">
              {/* Previous Lesson Button */}
              <button
                type="button"
                onClick={() => {
                  if (activeChapterIndex > 0) {
                    setActiveChapterIndex(activeChapterIndex - 1);
                  }
                }}
                disabled={activeChapterIndex === 0}
                className="px-3.5 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 hover:border-[#1B3B6F] dark:hover:border-[#6B94E8] text-xs font-bold text-zinc-700 dark:text-zinc-200 disabled:opacity-40 disabled:pointer-events-none transition flex items-center gap-1.5 cursor-pointer shadow-xs active:scale-95"
                title="رفتن به جلسه قبلی"
              >
                <ChevronRight className="w-4 h-4 rtl:rotate-0 ltr:rotate-180" />
                <span>جلسه قبلی</span>
              </button>

              {/* Center Status: Checkmark Button & Session Counter */}
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={handleToggleChapterComplete}
                  className={`px-3.5 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 cursor-pointer shadow-xs active:scale-95 ${
                    isChapterCompleted
                      ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800'
                      : 'bg-zinc-100 dark:bg-[#1E2024] border border-zinc-200 dark:border-zinc-800 text-zinc-700 dark:text-zinc-300 hover:border-[#1B3B6F]'
                  }`}
                  title={isChapterCompleted ? 'علامت‌گذاری به عنوان مطالعه‌نشده' : 'علامت‌گذاری به عنوان پایان‌یافته'}
                >
                  <CheckCircle2 className={`w-4 h-4 ${isChapterCompleted ? 'text-emerald-600 dark:text-emerald-400' : 'text-zinc-400'}`} />
                  <span>{isChapterCompleted ? 'تکمیل شد' : 'ثبت پایان جلسه'}</span>
                </button>

                <span className="text-xs font-mono text-zinc-500 font-num hidden sm:inline">
                  جلسه {toLocaleDigits(activeChapterIndex + 1, currentLang)} از {toLocaleDigits(course.chapters?.length || 1, currentLang)}
                </span>
              </div>

              {/* Next Lesson Button */}
              <button
                type="button"
                onClick={() => {
                  if (activeChapterIndex < (course.chapters?.length || 1) - 1) {
                    setActiveChapterIndex(activeChapterIndex + 1);
                  }
                }}
                disabled={activeChapterIndex >= (course.chapters?.length || 1) - 1}
                className="px-3.5 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 hover:border-[#1B3B6F] dark:hover:border-[#6B94E8] text-xs font-bold text-zinc-700 dark:text-zinc-200 disabled:opacity-40 disabled:pointer-events-none transition flex items-center gap-1.5 cursor-pointer shadow-xs active:scale-95"
                title="رفتن به جلسه بعدی"
              >
                <span>جلسه بعدی</span>
                <ChevronLeft className="w-4 h-4 rtl:rotate-0 ltr:rotate-180" />
              </button>
            </div>

            {/* Stage 9: Sabzlearn-Inspired Learning Workspace Tabs & AI Assistant */}
            <LessonWorkspaceTabs
              courseId={course.id}
              chapterId={activeChapter.id}
              courseTitle={courseTitle}
              chapterTitle={chapterTitle}
            />
          </div>

          {/* Sidebar Playlist Column (4 Cols) */}
          <div className="lg:col-span-4 space-y-4 sticky top-6">
            <CoursePlaylistSidebar
              courseId={course.id}
              chapters={course.chapters}
              activeChapterId={activeChapter.id}
              isEnrolled={isEnrolled}
              onSelectChapter={(idx) => setActiveChapterIndex(idx)}
              completedChapterIds={completedChapters}
            />

            {/* Scholar Office Notice */}
            <div className="p-4 rounded-2xl bg-white dark:bg-[#141518] border border-[#E5E7EB] dark:border-[#22242A] text-xs space-y-2 text-start">
              <div className="flex items-center gap-2 text-[#1B3B6F] dark:text-[#6B94E8]">
                <ShieldCheck className="w-4 h-4" />
                <span className="font-bold">
                  {dict.learn_drm_title}
                </span>
              </div>
              <p className="text-zinc-500 leading-relaxed text-[11px]">
                {dict.learn_drm_desc}
              </p>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
