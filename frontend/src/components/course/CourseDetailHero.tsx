'use client';

import React from 'react';
import { sanitizeHtml } from '@/lib/sanitizeHtml';
import Link from 'next/link';
import {
  Play,
  Clock,
  BookOpen,
  Headphones,
  CheckCircle2,
  Share2,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  ArrowRight,
  ArrowLeft,
} from 'lucide-react';
import { AudioCourse, toLocaleDigits } from '@/lib/data';
import { useLanguage } from '@/context/LanguageContext';
import { useAuth } from '@/context/AuthContext';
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
  onRequestLogin?: () => void;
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
    accent: '#E08A63',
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
  onRequestLogin,
  dict,
  currentLang,
  toLocale,
}: CourseDetailHeroProps) {
  const { localizeHref } = useLanguage();
  const { user, isAuthenticated } = useAuth();
  const disciplineBanner = getDisciplineBanner(course.subject, dict);

  // Enforce login even for free preview: unauthenticated users are directed to login first
  const targetLearnHref =
    !user || !isAuthenticated
      ? localizeHref(`/login?redirect=${encodeURIComponent(`/courses/${course.id}/learn`)}`)
      : localizeHref(`/courses/${course.id}/learn`);

  const scholarName = dict.scholar_name;

  const scholarRole =
    dict.course_scholar_title_desc;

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
    enroll_btn: dict.course_sticky_enroll_btn,
    enter_btn: dict.course_sticky_enter_btn,
    lifetime_support: dict.course_support_lifetime,
    tuition_label: dict.course_tuition_label,
    strikethrough_tuition: dict.course_strikethrough_tuition,
  };

  const handleShare = () => {
    if (typeof window !== 'undefined' && navigator.clipboard) {
      navigator.clipboard.writeText(window.location.href);
      alert(dict.course_link_copied);
    }
  };

  const isStudioCourse = course.content_kind === 'studio_course';
  const catalogHref = isStudioCourse ? '/courses' : '/lectures';
  const catalogLabel = isStudioCourse
    ? dict.nav_courses || 'دوره‌های آموزشی'
    : dict.nav_lectures_sessions || 'دروس و نشست‌ها';

  return (
    <div className="space-y-6">
      {/* Breadcrumb Navigation */}
      <nav aria-label="نشانی مسیر" className="flex items-center gap-2 text-[13px] text-zinc-500">
        <Link href={localizeHref('/')} className="hover:text-zinc-800 dark:hover:text-zinc-200">
          {t.home}
        </Link>
        <span>/</span>
        <Link href={localizeHref(catalogHref)} className="hover:text-zinc-800 dark:hover:text-zinc-200">
          {catalogLabel}
        </Link>
        <span>/</span>
        <Link
          href={localizeHref(`${catalogHref}?subject=${encodeURIComponent(course.subject)}`)}
          className="hover:text-zinc-800 dark:hover:text-zinc-200 text-[#B85D36] dark:text-[#E08A63]"
        >
          {disciplineBanner.label}
        </Link>
        <span>/</span>
        <span className="text-zinc-900 dark:text-zinc-100 line-clamp-1 font-medium">{title}</span>
      </nav>

      {/* 2-Column Responsive Hero Section */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Right Column: Title, Description, Scholar Card & 4 Key Bento Boxes */}
        <div className="lg:col-span-7 xl:col-span-8 min-w-0 space-y-6 text-start">
          {/* Top Badges Strip */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <span className="px-3 py-1 rounded-lg bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/20 dark:border-[#E08A63]/30 text-xs font-bold">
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
          <h1 className="text-xl sm:text-2xl font-bold text-zinc-900 dark:text-zinc-50 leading-snug">
            {title}
          </h1>

          {/* Academic Abstract / Description */}
          {description && (
            <div
              className="text-xs sm:text-sm text-zinc-600 dark:text-zinc-300 leading-[1.75] text-start cms-rich-content prose dark:prose-invert max-w-none"
              dangerouslySetInnerHTML={{ __html: sanitizeHtml(description) }}
            />
          )}

          {/* Official Scholar Bio */}
          <div className="p-4 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] flex items-center gap-3 shadow-xs min-w-0">
            <div className="flex items-center gap-3 min-w-0 flex-1">
              <img
                src="/images/ostad_zanjirzan.jpg"
                alt={scholarName}
                className="w-12 h-12 rounded-full object-cover shrink-0 border border-[#B85D36]/40 dark:border-[#E08A63]/50 shadow-xs"
              />
              <div className="min-w-0 flex-1">
                <h3 className="text-sm sm:text-base font-bold text-zinc-900 dark:text-zinc-100 truncate">
                  {scholarName}
                </h3>
              </div>
            </div>
          </div>

          {/* 4-Item Key Info Bento Grid (Responsive 2-col on compact/lg, 4-col on xl) */}
          <div className="grid grid-cols-2 md:grid-cols-2 xl:grid-cols-4 gap-3 pt-2">
            {/* Box 1: Status */}
            <div className="p-3.5 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] space-y-1.5 shadow-xs hover:border-[#B85D36]/30 transition min-w-0">
              <div className="flex items-center gap-1.5 text-[#6E655F] dark:text-[#A89F96]">
                <CheckCircle2 className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                <span className="text-xs sm:text-[13px] font-medium">{t.status_label}</span>
              </div>
              <span className="block text-sm font-bold text-zinc-900 dark:text-zinc-100 truncate">
                {course.status === 'in_progress' ? t.status_in_progress : t.status_completed}
              </span>
            </div>

            {/* Box 2: Duration */}
            <div className="p-3.5 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] space-y-1.5 shadow-xs hover:border-[#B85D36]/30 transition min-w-0">
              <div className="flex items-center gap-1.5 text-[#6E655F] dark:text-[#A89F96]">
                <Clock className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                <span className="text-xs sm:text-[13px] font-medium">{t.duration_label}</span>
              </div>
              <span className="block text-sm font-bold text-zinc-900 dark:text-zinc-100 font-num truncate">
                {duration}
              </span>
            </div>

            {/* Box 3: Sessions */}
            <div className="p-3.5 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] space-y-1.5 shadow-xs hover:border-[#B85D36]/30 transition min-w-0">
              <div className="flex items-center gap-1.5 text-[#6E655F] dark:text-[#A89F96]">
                <BookOpen className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                <span className="text-xs sm:text-[13px] font-medium">{t.sessions_label}</span>
              </div>
              <span className="block text-sm font-bold text-zinc-900 dark:text-zinc-100 font-num truncate">
                {toLocale(sessionsCount)} {t.sessions_unit}
              </span>
            </div>

            {/* Box 4: Delivery */}
            <div className="p-3.5 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] space-y-1.5 shadow-xs hover:border-[#B85D36]/30 transition min-w-0">
              <div className="flex items-center gap-1.5 text-[#6E655F] dark:text-[#A89F96]">
                <Headphones className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                <span className="text-xs sm:text-[13px] font-medium">{t.delivery_label}</span>
              </div>
              <span className="block text-sm font-bold text-zinc-900 dark:text-zinc-100 truncate">
                {t.delivery_val}
              </span>
            </div>
          </div>
        </div>

        {/* Left Column: Media Preview Frame & Tuition CTA Box */}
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

              <span className="text-[11px] font-mono text-zinc-400 bg-black/30 px-2 py-0.5 rounded-md">
                [{course.id.slice(-6).toUpperCase()}]
              </span>
            </div>

            {/* Center Simple Play Button leading directly to Full Player Theater */}
            <div className="absolute inset-0 flex items-center justify-center z-10 pointer-events-none">
              <Link
                href={targetLearnHref}
                onClick={(e) => {
                  triggerTactileHaptic('thump');
                  if ((!user || !isAuthenticated) && onRequestLogin) {
                    e.preventDefault();
                    onRequestLogin();
                  }
                }}
                className="group relative flex flex-col items-center pointer-events-auto cursor-pointer focus:outline-none"
                aria-label={t.preview_btn}
              >
                <div className="w-16 h-16 rounded-full bg-white/20 group-hover:bg-white/30 active:scale-95 backdrop-blur-md border border-white/40 text-white flex items-center justify-center transition shadow-2xl">
                  <Play className="w-8 h-8 fill-white translate-x-0.5 transition-transform group-hover:scale-110" />
                </div>
                <span className="absolute top-full mt-2.5 whitespace-nowrap text-xs font-medium text-white/95 drop-shadow-md group-hover:text-amber-200 transition-colors">
                  {t.preview_btn}
                </span>
              </Link>
            </div>

            {/* Bottom Scholar Subtle Motif */}
            <div className="flex items-center justify-between text-[11px] font-mono text-white/70 z-10">
              <span className="truncate max-w-[60%]">{scholarName}</span>
              <span className="font-num">{duration}</span>
            </div>

            {/* Background subtle radial glow (Anti-Slop compliant: contained strictly in player frame) */}
            <div className="absolute inset-0 bg-radial from-white/5 to-transparent pointer-events-none" />
          </div>

          {/* Quick Tuition & Primary Action Box */}
          <div className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] rounded-3xl p-5 space-y-4 shadow-xs text-start">
            <div className="flex items-baseline justify-between gap-2 border-b border-[#E6DFD5] dark:border-[#24262D] pb-3">
              <span className="text-[13px] text-zinc-600 dark:text-zinc-400 font-bold">{t.tuition_label}</span>
              <div className="text-end">
                <span className="text-lg sm:text-xl font-bold text-[#B85D36] dark:text-[#E08A63] font-num">
                  {price}
                </span>
              </div>
            </div>

            {/* Primary Action Button */}
            {isEnrolled ? (
              <Link
                href={localizeHref(`/courses/${course.id}/learn`)}
                onClick={() => triggerTactileHaptic('tick')}
                className="w-full py-3 px-5 rounded-2xl bg-[#B85D36] hover:bg-[#724423] dark:bg-[#E08A63] dark:hover:bg-[#B37932] text-white text-xs font-bold transition shadow-xs flex items-center justify-center gap-2 cursor-pointer"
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
                className="w-full py-3 px-5 rounded-2xl bg-[#B85D36] hover:bg-[#724423] dark:bg-[#E08A63] dark:hover:bg-[#B37932] text-white text-xs font-bold transition shadow-xs flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
              >
                <ShoppingBag className="w-4 h-4" />
                <span>{t.enroll_btn}</span>
              </button>
            )}

            {/* Guarantee Footnote */}
            <div className="flex items-center justify-center gap-2 text-[11px] text-zinc-500 dark:text-zinc-400 pt-1">
              <ShieldCheck className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
              <span>{t.lifetime_support}</span>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
