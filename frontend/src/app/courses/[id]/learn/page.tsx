'use client';

import React, { useState, useEffect, use } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowLeft, ShieldCheck, Radio, ChevronRight, ChevronLeft, CheckCircle2, Sparkles, ListVideo, X } from 'lucide-react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { Navbar } from '@/components/Navbar';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { useAuth } from '@/context/AuthContext';
import { coursesDatabase, toLocaleDigits } from '@/lib/data';
import { AudioVideoPlayerEngine } from '@/components/learn/AudioVideoPlayerEngine';
import { CoursePlaylistSidebar } from '@/components/course/CoursePlaylistSidebar';
import { LessonWorkspaceTabs, WorkspaceTabKey } from '@/components/learn/LessonWorkspaceTabs';
import { CourseScopedAITutor } from '@/components/learn/CourseScopedAITutor';
import { Skeleton, SkeletonRow } from '@/components/ui/Skeleton';
import { apiClient, API_BASE_URL } from '@/services/apiClient';
import { generateWebVTT, SubtitleCue } from '@/lib/subtitles';
import { SCHOLAR_NAME, getScholarName } from '@/lib/constants';
import { getLocalizedChapterTitle, getLocalizedSubject } from '@/lib/localization';

function isPrivateMediaSource(src?: string): boolean {
  if (!src) return false;
  const trimmed = src.trim();
  return (
    trimmed.startsWith('private/') ||
    trimmed.startsWith('/static/uploads/') ||
    trimmed.startsWith('/media/private/') ||
    trimmed.startsWith('http://minio:9000/') ||
    trimmed.includes('/private/')
  );
}

export default function CourseLearnTheaterPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const router = useRouter();
  const resolvedParams = use(params);
  const courseId = resolvedParams.id || 'course-mantiq-mabadi';
  const { courses, siteConfig } = useData();
  const aiEnabled = Boolean(siteConfig?.ai_enabled);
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
  const [chapterPercents, setChapterPercents] = useState<Record<number, number>>({});
  const lastSyncRef = React.useRef<{ chId: number; pct: number; ts: number }>({ chId: -1, pct: -1, ts: 0 });
  const [isAiPanelOpen, setIsAiPanelOpen] = useState(false);
  const [activeWorkspaceTab, setActiveWorkspaceTab] = useState<WorkspaceTabKey>('notes');
  const [drmToken, setDrmToken] = useState<string | null>(null);
  const [isFetchingDrmToken, setIsFetchingDrmToken] = useState(false);
  const [drmError, setDrmError] = useState<string | null>(null);
  const [drmRetryCounter, setDrmRetryCounter] = useState(0);
  const [chapterVttUrl, setChapterVttUrl] = useState<string | undefined>(undefined);
  const reduceMotion = useReducedMotion() ?? false;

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
          const pctMap: Record<number, number> = {};
          res.items.forEach((item) => {
            posMap[item.chapter_id] = item.last_pos_sec || 0;
            pctMap[item.chapter_id] = item.progress_percent || 0;
          });
          setChapterPositions(posMap);
          setChapterPercents(pctMap);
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
      audioUrl: '',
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

  const rawAudioUrl = activeChapter.audioUrl || course.sampleAudioUrl;
  const rawVideoUrl = activeChapter.videoUrl;
  const audioIsPrivate = isPrivateMediaSource(rawAudioUrl);
  const videoIsPrivate = isPrivateMediaSource(rawVideoUrl);
  const needsDrmToken = audioIsPrivate || videoIsPrivate;

  // Fetch signed DRM token when active chapter media is stored in private storage
  useEffect(() => {
    let mounted = true;
    setDrmToken(null);
    setDrmError(null);

    if (!user || isChapterLocked || !needsDrmToken) {
      setIsFetchingDrmToken(false);
      return () => {
        mounted = false;
      };
    }

    setIsFetchingDrmToken(true);
    apiClient.stream
      .getToken(user.id, course.id, activeChapter.id)
      .then((res) => {
        if (!mounted) return;
        if (res?.token) {
          setDrmToken(res.token);
        } else {
          setDrmError('دریافت مجوز امن پخش با خطا مواجه شد.');
        }
      })
      .catch((err: any) => {
        if (!mounted) return;
        console.warn('Failed to fetch DRM stream token:', err);
        setDrmError(err?.message || 'دریافت مجوز امن پخش با خطا مواجه شد.');
      })
      .finally(() => {
        if (mounted) {
          setIsFetchingDrmToken(false);
        }
      });

    return () => {
      mounted = false;
    };
  }, [user, course.id, activeChapter.id, isChapterLocked, needsDrmToken, drmRetryCounter]);

  // Fetch real backend-generated subtitles for the active chapter
  useEffect(() => {
    let mounted = true;
    setChapterVttUrl(undefined);

    if (!user || isChapterLocked) {
      return () => {
        mounted = false;
      };
    }

    apiClient.courses
      .getChapterSubtitles(course.id, activeChapter.id, 'json')
      .then((res) => {
        if (!mounted || !Array.isArray(res?.cues) || res.cues.length === 0) return;
        const normalized: SubtitleCue[] = res.cues.map((c, idx) => ({
          id: Number(c.id ?? idx + 1),
          start: Number(c.start ?? 0),
          end: Number(c.end ?? 0),
          text: {
            fa: c.text?.fa || '',
            ar: c.text?.ar || c.text?.fa || '',
            en: c.text?.en || c.text?.fa || '',
          },
        }));
        const vtt = generateWebVTT(normalized, currentLang);
        setChapterVttUrl(`data:text/vtt;charset=utf-8,${encodeURIComponent(vtt)}`);
      })
      .catch((err) => {
        console.warn('Failed to load chapter subtitles:', err);
      });

    return () => {
      mounted = false;
    };
  }, [user, course.id, activeChapter.id, isChapterLocked, currentLang]);

  const resolvedAudioUrl = audioIsPrivate
    ? drmToken
      ? `${API_BASE_URL}/stream/audio/${encodeURIComponent(course.id)}/${activeChapter.id}?token=${encodeURIComponent(drmToken)}`
      : undefined
    : rawAudioUrl;

  const resolvedVideoUrl = videoIsPrivate
    ? drmToken && rawVideoUrl
      ? `${API_BASE_URL}/stream/video-quality?src=${encodeURIComponent(rawVideoUrl)}&quality=original&token=${encodeURIComponent(drmToken)}`
      : undefined
    : rawVideoUrl;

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
      <div className="min-h-screen flex flex-col bg-[#F7F4EF] dark:bg-[#1F1A17] text-zinc-900 dark:text-zinc-100 transition-colors pb-8">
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
              <div className="p-4 rounded-2xl border border-stone-200/80 dark:border-stone-800 bg-white dark:bg-[#181614] space-y-4">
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
    <div className="min-h-screen flex flex-col bg-[#F7F4EF] dark:bg-[#1F1A17] text-[#1F1A17] dark:text-[#F7F4EF] transition-colors pb-8">
      <Navbar />

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6 w-full text-start">
        {/* Breadcrumb Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#E6DFD5] dark:border-[#22242A] pb-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-xs font-mono text-zinc-400">
              <Link href={localizeHref('/courses')} className="hover:text-zinc-700 dark:hover:text-zinc-200">
                {dict.learn_breadcrumb_courses || dict.nav_lectures}
              </Link>
              <span>/</span>
              <span className="text-[#B85D36] dark:text-[#E08A63]">
                {getLocalizedSubject(course.subject, currentLang)}
              </span>
            </div>
            <h1 className="text-xl sm:text-2xl font-bold text-[#1F1A17] dark:text-[#F7F4EF]">
              {courseTitle}
            </h1>
            <p className="text-xs text-zinc-500">
              {dict.learn_instructor_prefix || dict.course_instructor_label}{' '}
              {dict.scholar_name || getScholarName(currentLang)}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
            {activeWorkspaceTab !== 'quiz' && (
              <button
                type="button"
                onClick={() => setIsAiPanelOpen((prev) => !prev)}
                className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 cursor-pointer active:scale-95 ${
                  isAiPanelOpen
                    ? 'bg-[#B85D36] text-[#F7F4EF] shadow-xs'
                    : 'bg-[#FBF0EB] hover:bg-[#F5E2D8] dark:bg-[#211E1B] text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/25'
                }`}
              >
                {isAiPanelOpen ? (
                  <>
                    <ListVideo className="w-3.5 h-3.5 shrink-0" />
                    <span>سرفصل‌های دوره</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="w-3.5 h-3.5 shrink-0" />
                    <span>{aiEnabled ? 'دستیار هوشمند دوره' : `دستیار هوشمند دوره (${dict.ai_coming_soon_badge})`}</span>
                  </>
                )}
              </button>
            )}

            <Link
              href={localizeHref(`/courses/${course.id}`)}
              className="px-4 py-2 rounded-xl border border-[#E6DFD5] dark:border-[#22242A] text-xs font-bold text-zinc-700 dark:text-zinc-300 hover:border-[#B85D36] transition flex items-center gap-2"
            >
              <ArrowLeft className="w-3.5 h-3.5 rtl:rotate-0 ltr:rotate-180" />
              <span>{dict.learn_view_course_intro}</span>
            </Link>
          </div>
        </div>

        {/* 2-Column Grid: Player + Playlist */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Main Media & Interaction Column (8 Cols) */}
          <div className="lg:col-span-8 space-y-6">
            {course.course_type === 'online' && (
              <div className="p-4 sm:p-5 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] space-y-3 shadow-xs">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-[#B85D36]" />
                      <span className="text-xs font-bold text-[#B85D36] dark:text-[#E08A63]">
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
                      className="px-5 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-[#F7F4EF] font-bold text-xs shadow-xs transition flex items-center justify-center gap-2 cursor-pointer self-start sm:self-auto"
                    >
                      <Radio className="w-4 h-4 text-[#E8B874]" />
                      <span>
                        {dict.ui_join_live_skyroom_class}
                      </span>
                    </a>
                  ) : null}
                </div>
              </div>
            )}

            {!isChapterLocked && needsDrmToken && isFetchingDrmToken ? (
              <Skeleton className="w-full aspect-video rounded-2xl" />
            ) : !isChapterLocked && needsDrmToken && drmError ? (
              <div className="w-full aspect-video rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] flex flex-col items-center justify-center gap-3 p-6 text-center">
                <p className="text-sm font-bold text-[#1F1A17] dark:text-[#F7F4EF]">{drmError}</p>
                <button
                  type="button"
                  onClick={() => setDrmRetryCounter((n) => n + 1)}
                  className="px-4 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-[#F7F4EF] text-xs font-bold transition cursor-pointer"
                >
                  تلاش مجدد
                </button>
              </div>
            ) : (
              <AudioVideoPlayerEngine
                courseId={course.id}
                chapterId={activeChapter.id}
                courseTitle={courseTitle}
                chapterTitle={chapterTitle}
                instructorName={dict.scholar_name || SCHOLAR_NAME}
                audioUrl={resolvedAudioUrl}
                videoUrl={resolvedVideoUrl}
                vttUrl={chapterVttUrl}
                initialPositionSec={chapterPositions[activeChapter.id] || 0}
                initialProgressPercent={chapterPercents[activeChapter.id] || 0}
                isLocked={isChapterLocked}
                isCompleted={isChapterCompleted}
                price={locPrice}
                isFree={isFree}
                onToggleComplete={handleToggleChapterComplete}
                onProgressSync={(chId, pct, sec) => {
                  setChapterPositions((prev) => ({ ...prev, [chId]: sec }));
                  setChapterPercents((prev) => ({ ...prev, [chId]: Math.max(prev[chId] || 0, pct) }));
                  if (pct >= 90 && !completedChapters.includes(chId)) {
                    setCompletedChapters((prev) => [...prev, chId]);
                  }
                  if (user) {
                    const nowMs = Date.now();
                    const prevSync = lastSyncRef.current;
                    const changedEnough = prevSync.chId !== chId || pct >= prevSync.pct + 2 || (pct >= 90 && prevSync.pct < 90);
                    if (changedEnough || nowMs - prevSync.ts >= 10000) {
                      lastSyncRef.current = { chId, pct, ts: nowMs };
                      apiClient.courses
                        .syncProgress(course.id, chId, pct, sec)
                        .catch((err) => console.debug('Background progress sync deferred:', err));
                    }
                  }
                }}
                onChapterComplete={() => {
                  if (!completedChapters.includes(activeChapter.id)) {
                    setCompletedChapters((prev) => [...prev, activeChapter.id]);
                  }
                }}
              />
            )}

            {/* Lesson Navigation & Completion Action Bar */}
            <div className="p-3.5 sm:p-4 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] flex flex-wrap items-center justify-between gap-3 shadow-xs">
              {/* Previous Lesson Button */}
              <button
                type="button"
                onClick={() => {
                  if (activeChapterIndex > 0) {
                    setActiveChapterIndex(activeChapterIndex - 1);
                  }
                }}
                disabled={activeChapterIndex === 0}
                className="px-3.5 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 hover:border-[#B85D36] dark:hover:border-[#E08A63] text-xs font-bold text-zinc-700 dark:text-zinc-200 disabled:opacity-40 disabled:pointer-events-none transition flex items-center gap-1.5 cursor-pointer shadow-xs active:scale-95"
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
                      : 'bg-zinc-100 dark:bg-[#1E2024] border border-zinc-200 dark:border-zinc-800 text-zinc-700 dark:text-zinc-300 hover:border-[#B85D36]'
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
                className="px-3.5 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 hover:border-[#B85D36] dark:hover:border-[#E08A63] text-xs font-bold text-zinc-700 dark:text-zinc-200 disabled:opacity-40 disabled:pointer-events-none transition flex items-center gap-1.5 cursor-pointer shadow-xs active:scale-95"
                title="رفتن به جلسه بعدی"
              >
                <span>جلسه بعدی</span>
                <ChevronLeft className="w-4 h-4 rtl:rotate-0 ltr:rotate-180" />
              </button>
            </div>

            {/* Stage 9: Lesson Workspace Tabs (Transcripts, Attachments, Quiz) */}
            <LessonWorkspaceTabs
              courseId={course.id}
              chapterId={activeChapter.id}
              courseTitle={courseTitle}
              chapterTitle={chapterTitle}
              audioUrl={resolvedAudioUrl}
              vttUrl={chapterVttUrl}
              onActiveTabChange={(tab) => {
                setActiveWorkspaceTab(tab);
                if (tab === 'quiz') {
                  setIsAiPanelOpen(false);
                }
              }}
            />
          </div>

          {/* Sidebar Playlist / Course AI Tutor Column (4 Cols on Desktop) */}
          <div className="lg:col-span-4 space-y-4 lg:sticky lg:top-6">
            <AnimatePresence mode="wait">
              {isAiPanelOpen && activeWorkspaceTab !== 'quiz' ? (
                <motion.div
                  key="sidebar-course-ai"
                  initial={reduceMotion ? false : { opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={reduceMotion ? undefined : { opacity: 0, y: -6 }}
                  transition={{ duration: reduceMotion ? 0 : 0.18, ease: [0.16, 1, 0.3, 1] }}
                  className="hidden lg:block space-y-2"
                >
                  <div className="flex items-center justify-between px-3 py-2 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A]">
                    <span className="text-xs font-bold text-[#B85D36] dark:text-[#E08A63] flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5" />
                      <span>دستیار هوشمند کل دوره</span>
                    </span>
                    <button
                      type="button"
                      onClick={() => setIsAiPanelOpen(false)}
                      className="text-[11px] font-bold text-zinc-500 hover:text-[#B85D36] transition cursor-pointer flex items-center gap-1"
                    >
                      <ListVideo className="w-3.5 h-3.5" />
                      <span>بازگشت به سرفصل‌ها</span>
                    </button>
                  </div>
                  <CourseScopedAITutor
                    courseId={course.id}
                    courseTitle={courseTitle}
                    chapterId={activeChapter.id}
                    chapterTitle={chapterTitle}
                    subject={course.subject}
                    compact
                  />
                </motion.div>
              ) : (
                <motion.div
                  key="sidebar-course-playlist"
                  initial={reduceMotion ? false : { opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={reduceMotion ? undefined : { opacity: 0, y: -6 }}
                  transition={{ duration: reduceMotion ? 0 : 0.18, ease: [0.16, 1, 0.3, 1] }}
                >
                  <CoursePlaylistSidebar
                    courseId={course.id}
                    chapters={course.chapters}
                    activeChapterId={activeChapter.id}
                    isEnrolled={isEnrolled}
                    onSelectChapter={(idx) => setActiveChapterIndex(idx)}
                    completedChapterIds={completedChapters}
                  />
                </motion.div>
              )}
            </AnimatePresence>

            {/* Always show playlist on mobile even when AI drawer is open */}
            {isAiPanelOpen && activeWorkspaceTab !== 'quiz' && (
              <div className="lg:hidden">
                <CoursePlaylistSidebar
                  courseId={course.id}
                  chapters={course.chapters}
                  activeChapterId={activeChapter.id}
                  isEnrolled={isEnrolled}
                  onSelectChapter={(idx) => setActiveChapterIndex(idx)}
                  completedChapterIds={completedChapters}
                />
              </div>
            )}

            {/* Scholar Office Notice */}
            <div className="p-4 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] text-xs space-y-2 text-start">
              <div className="flex items-center gap-2 text-[#B85D36] dark:text-[#E08A63]">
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

      {/* Mobile Coursera-Style Full-Height AI Drawer */}
      <AnimatePresence>
        {isAiPanelOpen && activeWorkspaceTab !== 'quiz' && (
          <motion.div
            key="mobile-ai-drawer-backdrop"
            role="dialog"
            aria-modal="true"
            aria-label="دستیار هوشمند دوره"
            initial={reduceMotion ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={reduceMotion ? undefined : { opacity: 0 }}
            transition={{ duration: reduceMotion ? 0 : 0.18 }}
            className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs lg:hidden flex flex-col justify-end"
            onClick={() => setIsAiPanelOpen(false)}
          >
            <motion.div
              key="mobile-ai-drawer-sheet"
              initial={reduceMotion ? false : { y: '100%' }}
              animate={{ y: 0 }}
              exit={reduceMotion ? undefined : { y: '100%' }}
              transition={{ duration: reduceMotion ? 0 : 0.24, ease: [0.16, 1, 0.3, 1] }}
              className="bg-[#F7F4EF] dark:bg-[#181614] rounded-t-3xl max-h-[90vh] flex flex-col overflow-hidden border-t border-[#E6DFD5] dark:border-[#2A2622]"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-center justify-between px-4 py-3 border-b border-[#E6DFD5] dark:border-[#2A2622] shrink-0">
                <span className="text-xs font-bold text-[#B85D36] dark:text-[#E08A63] flex items-center gap-2">
                  <Sparkles className="w-4 h-4" />
                  <span>دستیار هوشمند دوره</span>
                </span>
                <button
                  type="button"
                  onClick={() => setIsAiPanelOpen(false)}
                  className="p-1.5 rounded-lg text-zinc-500 hover:bg-zinc-200/60 dark:hover:bg-zinc-800 cursor-pointer"
                  aria-label="بستن دستیار هوشمند"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              <div className="p-3 overflow-y-auto flex-1">
                <CourseScopedAITutor
                  courseId={course.id}
                  courseTitle={courseTitle}
                  chapterId={activeChapter.id}
                  chapterTitle={chapterTitle}
                  subject={course.subject}
                  compact
                />
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
