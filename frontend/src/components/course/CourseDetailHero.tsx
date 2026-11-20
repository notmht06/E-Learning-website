'use client';

import React from 'react';
import Link from 'next/link';
import {
  Play,
  Pause,
  Clock,
  BookOpen,
  Headphones,
  CheckCircle2,
  Share2,
  Star,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  ArrowRight,
  ArrowLeft,
  Volume2,
} from 'lucide-react';
import { AudioCourse, toLocaleDigits } from '@/lib/data';
import { useLanguage } from '@/context/LanguageContext';
import { useAuth } from '@/context/AuthContext';
import { usePlayer } from '@/context/PlayerContext';
import { triggerTactileHaptic } from '@/lib/haptics';

interface CourseDetailHeroProps {
  course: AudioCourse;
  title: string;
  level: string;
  duration: string;
  sessionsCount: number;
  description?: string;
  price: string;
  isEnrolled: boolean;
  isLoading: boolean;
  onEnroll: () => void;
  dict: Record<string, string>;
  currentLang: string;
  toLocale: (val: number | string) => string;
}

function getDisciplineBanner(subject: string = '', dict: Record<string, string>) {
  const s = subject.trim().toLowerCase();
  if (s.includes('منطق') || s.includes('logic')) {
    return {
      gradient: 'bg-gradient-to-br from-[#1E2D4A] via-[#152035] to-[#0D1422]',
      accent: '#7EB0EA',
      label: dict.discipline_mantiq,
    };
  }
  if (s.includes('کلام') || s.includes('theology')) {
    return {
      gradient: 'bg-gradient-to-br from-[#163326] via-[#0F231A] to-[#08140E]',
      accent: '#5EEAD4',
      label: dict.discipline_kalam,
    };
  }
  if (s.includes('عرفان') || s.includes('mysticism')) {
    return {
      gradient: 'bg-gradient-to-br from-[#3B1824] via-[#281018] to-[#14080C]',
      accent: '#F472B6',
      label: dict.discipline_irfan,
    };
  }
  if (s.includes('اصول') || s.includes('فقه') || s.includes('jurisprudence')) {
    return {
      gradient: 'bg-gradient-to-br from-[#382818] via-[#251A10] to-[#150F09]',
      accent: '#E0A96D',
      label: dict.discipline_usul,
    };
  }
  if (s.includes('تفسیر') || s.includes('tafsir') || s.includes('quran')) {
    return {
      gradient: 'bg-gradient-to-br from-[#143038] via-[#0D2026] to-[#071317]',
      accent: '#2DD4BF',
      label: dict.discipline_exegesis,
    };
  }
  return {
    gradient: 'bg-gradient-to-br from-[#3D2314] via-[#2A180E] to-[#170C06]',
    accent: '#C58B43',
    label: dict.discipline_hikmat,
  };
}

export function CourseDetailHero({
  course,
  title,
  level,
  duration,
  sessionsCount,
  description,
  price,
  isEnrolled,
  isLoading,
  onEnroll,
  dict,
  currentLang,
  toLocale,
}: CourseDetailHeroProps) {
  const { localizeHref } = useLanguage();
  const { user, isAuthenticated } = useAuth();
  const {
    currentCourse,
    currentChapterIndex,
    isPlaying,
    currentTime,
    duration: playerDuration,
    togglePlay,
    playTrack,
    seek,
  } = usePlayer();
  const disciplineBanner = getDisciplineBanner(course.subject, dict);

  const targetLearnHref = !user || !isAuthenticated
    ? localizeHref(`/login?redirect=${encodeURIComponent(`/courses/${course.id}/learn`)}`)
    : localizeHref(`/courses/${course.id}/learn`);

  const scholarName = dict.scholar_name;

  const scholarRole =
    dict.course_scholar_title_desc;

  const isThisCourse = currentCourse?.id === course.id;
  const isPreviewActive = isThisCourse && currentChapterIndex === 0;
  const isPreviewPlaying = isPreviewActive && isPlaying;

  const handleTogglePreview = (e: React.MouseEvent) => {
    e.preventDefault();
    triggerTactileHaptic('thump');
    if (isPreviewActive) {
      togglePlay();
    } else {
      playTrack(course, 0);
    }
  };

  const formatTime = (sec: number) => {
    if (isNaN(sec) || sec < 0) return '۰۰:۰۰';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    const str = `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
    return toLocaleDigits(str, currentLang as any);
  };

  const progressPercent =
    playerDuration > 0
      ? Math.min(100, Math.max(0, (currentTime / playerDuration) * 100))
      : 0;

  const handleSeek = (e: React.MouseEvent<HTMLDivElement>) => {
    e.stopPropagation();
    const rect = e.currentTarget.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const ratio = Math.max(0, Math.min(1, clickX / rect.width));
    const targetTime = ratio * (playerDuration || 180);
    seek(targetTime);
  };

  const t = {
    home: dict.nav_home,
    courses: dict.nav_courses,
    status_label: dict.course_status_label,
    status_completed: dict.course_status_completed,
    status_in_progress: dict.course_status_in_progress,
    duration_label: dict.catalog_duration_label,
    sessions_label: dict.catalog_lessons_count_label,
    sessions_unit: dict.course_unit_sessions,
    delivery_label: dict.course_delivery_method_label,
    delivery_val: dict.course_delivery_method_val,
    preview_btn: dict.course_preview_sample_btn,
    preview_playing: dict.course_preview_playing,
    enroll_btn: dict.course_sticky_enroll_btn,
    enter_btn: dict.course_sticky_enter_btn,
    lifetime_support: dict.course_support_lifetime,
    tuition_label: dict.course_tuition_label,
    strikethrough_tuition: dict.course_strikethrough_tuition,
    satisfaction: dict.course_scholarly_satisfaction,
  };

  const handleShare = () => {
    if (typeof window !== 'undefined' && navigator.clipboard) {
      navigator.clipboard.writeText(window.location.href);
      alert(dict.course_link_copied);
    }
  };

  return (
    <div className="space-y-6">
      {/* Breadcrumb Navigation */}
      <nav aria-label="نشانی مسیر" className="flex items-center gap-2 text-xs font-mono text-zinc-400">
        <Link href={localizeHref('/')} className="hover:text-zinc-700 dark:hover:text-zinc-200">
          {t.home}
        </Link>
        <span>/</span>
        <Link href={localizeHref('/courses')} className="hover:text-zinc-700 dark:hover:text-zinc-200">
          {t.courses}
        </Link>
        <span>/</span>
        <Link
          href={localizeHref(`/courses?subject=${encodeURIComponent(course.subject)}`)}
          className="hover:text-zinc-700 dark:hover:text-zinc-200 text-[#8A532B] dark:text-[#C58B43]"
        >
          {disciplineBanner.label}
        </Link>
        <span>/</span>
        <span className="text-zinc-900 dark:text-zinc-100 line-clamp-1">{title}</span>
      </nav>

      {/* 2-Column Responsive Hero Section */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Right Column: Title, Description, Scholar Card & 4 Key Bento Boxes */}
        <div className="lg:col-span-7 xl:col-span-8 min-w-0 space-y-6 text-start">
          {/* Top Badges Strip */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <span className="px-3 py-1 rounded-lg bg-[#8A532B]/10 dark:bg-[#C58B43]/15 text-[#8A532B] dark:text-[#C58B43] border border-[#8A532B]/20 dark:border-[#C58B43]/30 text-xs font-bold">
                {level}
              </span>
              <span className="px-3 py-1 rounded-lg bg-zinc-100 dark:bg-[#1C1E22] border border-zinc-200 dark:border-zinc-800 text-xs font-medium text-zinc-700 dark:text-zinc-300 flex items-center gap-1.5">
                <span
                  className="w-2 h-2 rounded-full"
                  style={{ backgroundColor: disciplineBanner.accent }}
                />
                <span>{disciplineBanner.label}</span>
              </span>
            </div>

            <button
              type="button"
              onClick={handleShare}
              className="p-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition cursor-pointer"
              title="اشتراک‌گذاری دوره"
              aria-label="اشتراک‌گذاری دوره"
            >
              <Share2 className="w-4 h-4" />
            </button>
          </div>

          {/* Course Main Heading */}
          <h1 className="text-xl sm:text-2xl font-bold text-zinc-900 dark:text-zinc-50 tracking-tight leading-snug">
            {title}
          </h1>

          {/* Academic Abstract / Description */}
          {description && (
            <div
              className="text-xs sm:text-sm text-zinc-600 dark:text-zinc-300 leading-relaxed text-justify cms-rich-content prose dark:prose-invert max-w-none"
              dangerouslySetInnerHTML={{ __html: description }}
            />
          )}

          {/* Official Scholar Bio & Rating Strip */}
          <div className="p-4 rounded-2xl bg-white dark:bg-[#141518] border border-[#E6E1D8] dark:border-[#24262D] flex flex-wrap sm:flex-nowrap items-center justify-between gap-3 shadow-xs min-w-0">
            <div className="flex items-center gap-3 min-w-0 flex-1">
              <img
                src="/images/ostad_zanjirzan.jpg"
                alt={scholarName}
                className="w-12 h-12 rounded-full object-cover shrink-0 border border-[#8A532B]/40 dark:border-[#C58B43]/50 shadow-xs"
              />
              <div className="min-w-0 flex-1">
                <h3 className="text-xs sm:text-sm font-bold text-zinc-900 dark:text-zinc-100 truncate">
                  {scholarName}
                </h3>
                <p className="text-[11px] sm:text-xs text-zinc-500 dark:text-zinc-400 truncate">
                  {scholarRole}
                </p>
              </div>
            </div>

            <a
              href="#course-reviews"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-amber-500/10 hover:bg-amber-500/20 border border-amber-500/20 text-xs font-mono text-amber-700 dark:text-amber-300 shrink-0 transition cursor-pointer active:scale-95 whitespace-nowrap"
              title="مشاهده نظرات و ارزیابی‌های علمی دوره"
            >
              <Star className="w-3.5 h-3.5 fill-amber-500 text-amber-500" />
              <span>{t.satisfaction}</span>
            </a>
          </div>

          {/* 4-Item Key Info Bento Grid (Responsive 2-col on compact/lg, 4-col on xl) */}
          <div className="grid grid-cols-2 md:grid-cols-2 xl:grid-cols-4 gap-3 pt-2">
            {/* Box 1: Status */}
            <div className="p-3.5 rounded-2xl bg-white dark:bg-[#141518] border border-[#E6E1D8] dark:border-[#24262D] space-y-1 shadow-xs hover:border-[#8A532B]/30 transition min-w-0">
              <div className="flex items-center gap-1.5 text-zinc-400">
                <CheckCircle2 className="w-3.5 h-3.5 text-[#8A532B] dark:text-[#C58B43]" />
                <span className="text-[11px] font-mono">{t.status_label}</span>
              </div>
              <span className="block text-xs font-bold text-zinc-900 dark:text-zinc-100 truncate">
                {course.status === 'in_progress' ? t.status_in_progress : t.status_completed}
              </span>
            </div>

            {/* Box 2: Duration */}
            <div className="p-3.5 rounded-2xl bg-white dark:bg-[#141518] border border-[#E6E1D8] dark:border-[#24262D] space-y-1 shadow-xs hover:border-[#8A532B]/30 transition min-w-0">
              <div className="flex items-center gap-1.5 text-zinc-400">
                <Clock className="w-3.5 h-3.5 text-[#8A532B] dark:text-[#C58B43]" />
                <span className="text-[11px] font-mono">{t.duration_label}</span>
              </div>
              <span className="block text-xs font-bold text-zinc-900 dark:text-zinc-100 font-num truncate">
                {duration}
              </span>
            </div>

            {/* Box 3: Sessions */}
            <div className="p-3.5 rounded-2xl bg-white dark:bg-[#141518] border border-[#E6E1D8] dark:border-[#24262D] space-y-1 shadow-xs hover:border-[#8A532B]/30 transition min-w-0">
              <div className="flex items-center gap-1.5 text-zinc-400">
                <BookOpen className="w-3.5 h-3.5 text-[#8A532B] dark:text-[#C58B43]" />
                <span className="text-[11px] font-mono">{t.sessions_label}</span>
              </div>
              <span className="block text-xs font-bold text-zinc-900 dark:text-zinc-100 font-num truncate">
                {toLocale(sessionsCount)} {t.sessions_unit}
              </span>
            </div>

            {/* Box 4: Delivery */}
            <div className="p-3.5 rounded-2xl bg-white dark:bg-[#141518] border border-[#E6E1D8] dark:border-[#24262D] space-y-1 shadow-xs hover:border-[#8A532B]/30 transition min-w-0">
              <div className="flex items-center gap-1.5 text-zinc-400">
                <Headphones className="w-3.5 h-3.5 text-[#8A532B] dark:text-[#C58B43]" />
                <span className="text-[11px] font-mono">{t.delivery_label}</span>
              </div>
              <span className="block text-[11px] sm:text-xs font-bold text-zinc-900 dark:text-zinc-100 truncate">
                {t.delivery_val}
              </span>
            </div>
          </div>
        </div>

        {/* Left Column: Interactive Media Preview Frame & Tuition CTA Box */}
        <div className="lg:col-span-5 xl:col-span-4 min-w-0 space-y-4">
          {/* 16:9 Media Preview Player Frame */}
          <div
            className={`w-full aspect-video rounded-3xl ${disciplineBanner.gradient} border border-white/10 relative overflow-hidden shadow-xl flex flex-col justify-between p-4 sm:p-5 text-white select-none`}
          >
            {/* Top Frame Accents */}
            <div className="flex items-center justify-between z-10">
              <span className="px-2.5 py-1 rounded-full bg-black/40 backdrop-blur-md border border-white/10 text-[11px] font-mono flex items-center gap-1.5">
                <span
                  className="w-1.5 h-1.5 rounded-full"
                  style={{ backgroundColor: disciplineBanner.accent }}
                />
                <span>{disciplineBanner.label}</span>
              </span>

              {isPreviewActive ? (
                <span className="px-2.5 py-0.5 rounded-md bg-amber-500/20 text-amber-200 border border-amber-500/30 text-[11px] font-mono flex items-center gap-1.5">
                  <span className="flex gap-0.5 items-end h-2.5">
                    <span
                      className={`w-0.5 bg-amber-400 rounded-full ${
                        isPreviewPlaying ? 'animate-pulse' : ''
                      }`}
                      style={{ height: isPreviewPlaying ? '10px' : '4px' }}
                    />
                    <span
                      className={`w-0.5 bg-amber-400 rounded-full ${
                        isPreviewPlaying ? 'animate-pulse delay-75' : ''
                      }`}
                      style={{ height: isPreviewPlaying ? '12px' : '8px' }}
                    />
                    <span
                      className={`w-0.5 bg-amber-400 rounded-full ${
                        isPreviewPlaying ? 'animate-pulse delay-150' : ''
                      }`}
                      style={{ height: isPreviewPlaying ? '8px' : '6px' }}
                    />
                  </span>
                  <span>{isPreviewPlaying ? 'در حال پخش صوتی' : 'متوقف شده'}</span>
                </span>
              ) : (
                <span className="text-[11px] font-mono text-zinc-400 bg-black/30 px-2 py-0.5 rounded-md">
                  [{course.id.slice(-6).toUpperCase()}]
                </span>
              )}
            </div>

            {/* Center Play/Pause Button & Direct In-Place Audio Trigger */}
            <div className="absolute inset-0 flex items-center justify-center z-10 pointer-events-none">
              <button
                type="button"
                onClick={handleTogglePreview}
                className="group relative flex flex-col items-center pointer-events-auto cursor-pointer focus:outline-none"
                aria-label={isPreviewPlaying ? 'توقف پخش پیش‌نمایش' : t.preview_btn}
              >
                <div className="w-16 h-16 rounded-full bg-white/20 group-hover:bg-white/30 active:scale-95 backdrop-blur-md border border-white/40 text-white flex items-center justify-center transition shadow-2xl">
                  {isPreviewPlaying ? (
                    <Pause className="w-7 h-7 fill-white" />
                  ) : (
                    <Play className="w-7 h-7 fill-white translate-x-0.5 transition-transform group-hover:scale-110" />
                  )}
                </div>
                <span className="absolute top-full mt-2.5 whitespace-nowrap text-xs font-medium text-white/95 drop-shadow-md group-hover:text-amber-200 transition-colors">
                  {isPreviewPlaying
                    ? 'توقف پخش پیش‌نمایش جلسه اول'
                    : isPreviewActive
                    ? 'ادامه پخش پیش‌نمایش جلسه اول'
                    : t.preview_btn}
                </span>
              </button>
            </div>

            {/* Bottom Scrubber & Metadata Bar */}
            <div className="z-10 space-y-2">
              {isPreviewActive ? (
                <div className="space-y-1.5 bg-black/40 backdrop-blur-md p-2 rounded-xl border border-white/10">
                  {/* Progress scrubber */}
                  <div
                    onClick={handleSeek}
                    className="w-full h-1.5 bg-white/20 rounded-full cursor-pointer overflow-hidden relative group/seek"
                  >
                    <div
                      className="h-full bg-amber-400 rounded-full transition-[width] duration-150"
                      style={{ width: `${progressPercent}%` }}
                    />
                  </div>
                  <div className="flex items-center justify-between text-[10px] font-mono text-zinc-300">
                    <span className="font-num">
                      {formatTime(currentTime)} / {formatTime(playerDuration || 180)}
                    </span>
                    <Link
                      href={targetLearnHref}
                      className="text-amber-300 hover:text-white flex items-center gap-1 transition cursor-pointer"
                      title="ورود به سامانه آموزش کامل"
                    >
                      <span>سامانه آموزش</span>
                      <ArrowLeft className="w-3 h-3 rtl:rotate-180" />
                    </Link>
                  </div>
                </div>
              ) : (
                <div className="flex items-center justify-between text-[11px] font-mono text-white/70">
                  <span className="truncate max-w-[60%]">{scholarName}</span>
                  <span className="font-num">{duration}</span>
                </div>
              )}
            </div>

            {/* Background subtle radial glow (Anti-Slop compliant: contained strictly in player frame) */}
            <div className="absolute inset-0 bg-radial from-white/5 to-transparent pointer-events-none" />
          </div>

          {/* Quick Tuition & Primary Action Box */}
          <div className="bg-white dark:bg-[#141518] border border-[#E6E1D8] dark:border-[#24262D] rounded-3xl p-5 space-y-4 shadow-xs text-start">
            <div className="flex items-baseline justify-between gap-2 border-b border-[#E6E1D8] dark:border-[#24262D] pb-3">
              <span className="text-xs text-zinc-500 font-bold">{t.tuition_label}</span>
              <div className="text-end">
                <span className="line-through text-xs text-zinc-400 block font-num">
                  {t.strikethrough_tuition}
                </span>
                <span className="text-lg sm:text-xl font-bold text-[#8A532B] dark:text-[#C58B43] font-num">
                  {price}
                </span>
              </div>
            </div>

            {/* Primary Action Button */}
            {isEnrolled ? (
              <Link
                href={localizeHref(`/courses/${course.id}/learn`)}
                onClick={() => triggerTactileHaptic('tick')}
                className="w-full py-3 px-5 rounded-2xl bg-[#8A532B] hover:bg-[#724423] dark:bg-[#C58B43] dark:hover:bg-[#B37932] text-white text-xs font-bold transition shadow-xs flex items-center justify-center gap-2 cursor-pointer"
              >
                <Play className="w-4 h-4 fill-current" />
                <span>{t.enter_btn}</span>
                {currentLang === 'en' ? (
                  <ArrowRight className="w-4 h-4" />
                ) : (
                  <ArrowLeft className="w-4 h-4" />
                )}
              </Link>
            ) : (
              <button
                type="button"
                onClick={() => {
                  triggerTactileHaptic('tick');
                  onEnroll();
                }}
                disabled={isLoading}
                className="w-full py-3 px-5 rounded-2xl bg-[#8A532B] hover:bg-[#724423] dark:bg-[#C58B43] dark:hover:bg-[#B37932] text-white text-xs font-bold transition shadow-xs flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
              >
                <ShoppingBag className="w-4 h-4" />
                <span>{t.enroll_btn}</span>
              </button>
            )}

            {/* Guarantee Footnote */}
            <div className="flex items-center justify-center gap-2 text-[11px] text-zinc-500 dark:text-zinc-400 pt-1">
              <ShieldCheck className="w-4 h-4 text-[#8A532B] dark:text-[#C58B43] shrink-0" />
              <span>{t.lifetime_support}</span>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
