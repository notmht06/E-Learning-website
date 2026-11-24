'use client';

import React from 'react';
import Link from 'next/link';
import {
  Bookmark,
  Play,
  Radio,
  ArrowLeft,
  ArrowRight,
  Video,
  Headphones,
  Brain,
  ShieldCheck,
  Sparkles,
  Scroll,
  Scale,
  BookOpen,
  Compass,
} from 'lucide-react';
import { AudioCourse } from '@/lib/data';
import { getLocalizedCourse } from '@/lib/localization';
import { useLanguage } from '@/context/LanguageContext';
import { useBookmarks } from '@/hooks/useBookmarks';
import { usePlayer } from '@/context/PlayerContext';
import { useAuth } from '@/context/AuthContext';
import { triggerTactileHaptic } from '@/lib/haptics';
import { Button } from '@/components/ui';

export interface CourseCardProps {
  course: AudioCourse;
  isPlaying?: boolean;
  onPlaySample?: () => void;
  index?: number;
}

function getDisciplineBanner(subject: string = '', dict: Record<string, string>) {
  const s = subject.trim().toLowerCase();
  if (s.includes('منطق') || s.includes('logic')) {
    return {
      gradient: 'bg-gradient-to-br from-[#1E2D4A] via-[#152035] to-[#0D1422]',
      accent: '#7EB0EA',
      label: dict.discipline_mantiq,
      icon: Brain,
    };
  }
  if (s.includes('کلام') || s.includes('theology')) {
    return {
      gradient: 'bg-gradient-to-br from-[#163326] via-[#0F231A] to-[#08140E]',
      accent: '#5EEAD4',
      label: dict.discipline_kalam,
      icon: ShieldCheck,
    };
  }
  if (s.includes('عرفان') || s.includes('mysticism')) {
    return {
      gradient: 'bg-gradient-to-br from-[#3B1824] via-[#281018] to-[#14080C]',
      accent: '#F472B6',
      label: dict.discipline_irfan,
      icon: Sparkles,
    };
  }
  if (s.includes('اصول') || s.includes('usul')) {
    return {
      gradient: 'bg-gradient-to-br from-[#382818] via-[#251A10] to-[#150F09]',
      accent: '#E0A96D',
      label: dict.discipline_usul,
      icon: Scroll,
    };
  }
  if (s.includes('فقه') || s.includes('jurisprudence')) {
    return {
      gradient: 'bg-gradient-to-br from-[#2E2015] via-[#1F150D] to-[#120C08]',
      accent: '#D4975A',
      label: 'فقه استدلالی',
      icon: Scale,
    };
  }
  if (s.includes('تفسیر') || s.includes('tafsir') || s.includes('quran')) {
    return {
      gradient: 'bg-gradient-to-br from-[#143038] via-[#0D2026] to-[#071317]',
      accent: '#2DD4BF',
      label: dict.discipline_exegesis,
      icon: BookOpen,
    };
  }
  return {
    gradient: 'bg-gradient-to-br from-[#3D2314] via-[#2A180E] to-[#170C06]',
    accent: '#6B94E8',
    label: dict.discipline_hikmat,
    icon: Compass,
  };
}

export function CourseCard({
  course,
  isPlaying: externalIsPlaying,
  onPlaySample,
  index = 0,
}: CourseCardProps) {
  const { currentLang, dict, toLocale, localizeHref } = useLanguage();
  const { isBookmarked, toggleBookmark } = useBookmarks();
  const { playTrack, togglePlay, currentCourse, isPlaying: playerIsPlaying } = usePlayer();
  const { user, isAuthenticated } = useAuth();

  const targetLearnHref = !user || !isAuthenticated
    ? localizeHref(`/login?redirect=${encodeURIComponent(`/courses/${course.id}/learn`)}`)
    : localizeHref(`/courses/${course.id}/learn`);

  const bookmarked = isBookmarked(course.id);
  const loc = getLocalizedCourse(course, currentLang);
  const title = loc?.title || course.title_fa;
  const isOnline = course.course_type === 'online';
  const price = loc?.price || course.price_fa || dict.ui_free_endowment;

  const isThisCoursePlaying =
    externalIsPlaying !== undefined
      ? externalIsPlaying
      : currentCourse?.id === course.id && playerIsPlaying;

  const isFree =
    price.toLowerCase().includes('رایگان') ||
    price.toLowerCase().includes('free') ||
    price.toLowerCase().includes('مجاني') ||
    price.toLowerCase().includes('وقف');

  const discipline = getDisciplineBanner(course.subject, dict);

  const modeLabel = isOnline
    ? dict.skyroom_badge
    : dict.courses_offline_badge;

  const bookmarkLabel = bookmarked
    ? dict.catalog_bookmark_remove
    : dict.catalog_bookmark_add;

  const enterButtonText =
    currentLang === 'en'
      ? 'Enter Course'
      : currentLang === 'ar'
      ? 'الدخول إلى قاعة الدرس'
      : dict.catalog_enter_course;

  const handleBookmarkClick = (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    triggerTactileHaptic('ribbon');
    toggleBookmark(course.id);
  };

  return (
    <article
      className={`group h-full flex flex-col justify-between rounded-2xl border border-zinc-200/90 bg-white dark:border-zinc-800/80 dark:bg-[#141518] overflow-hidden transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] hover:-translate-y-1.5 hover:shadow-xl hover:shadow-black/5 dark:hover:shadow-black/40 hover:border-[#1B3B6F]/60 dark:hover:border-[#6B94E8]/60 cursor-pointer ${
        isThisCoursePlaying
          ? 'border-[#1B3B6F] dark:border-[#6B94E8] ring-1 ring-[#1B3B6F]/30 dark:ring-[#6B94E8]/30 shadow-md'
          : ''
      }`}
    >
      {/* 16:9 Media Banner */}
      <div className="group/media relative aspect-video w-full overflow-hidden bg-[#0C0D0E] select-none shrink-0">
        {course.thumbnail ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={course.thumbnail}
            alt={title}
            className="h-full w-full object-cover transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-500 ease-out motion-safe:[@media(hover:hover)]:group-hover:brightness-105"
          />
        ) : (
          <div
            className={`relative h-full w-full ${discipline.gradient} flex flex-col justify-center items-center p-4 select-none transition-transform duration-500 ease-out`}
          >
            {/* Classical Manuscript Filigree Borders */}
            <div className="absolute inset-1.5 rounded-lg border border-white/10 pointer-events-none" />
            <div className="absolute inset-2 rounded-md border border-dashed border-white/5 pointer-events-none" />

            {/* Bespoke Octagonal Manuscript Crest & Calligraphic Title */}
            <div className="relative z-1 text-center px-4 space-y-2.5 flex flex-col items-center">
              <div className="w-9 h-9 flex items-center justify-center text-[#D4A15E]">
                <svg
                  viewBox="0 0 36 36"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                  className="w-8 h-8"
                  aria-hidden="true"
                >
                  <polygon
                    points="18,2 29.3,6.7 34,18 29.3,29.3 18,34 6.7,29.3 2,18 6.7,6.7"
                    stroke="currentColor"
                    strokeWidth="1.25"
                    strokeOpacity="0.85"
                  />
                  <polygon
                    points="18,6 26.5,9.5 30,18 26.5,26.5 18,30 9.5,26.5 6,18 9.5,9.5"
                    stroke="currentColor"
                    strokeWidth="0.8"
                    strokeOpacity="0.45"
                  />
                  <circle cx="18" cy="18" r="2.2" fill="currentColor" fillOpacity="0.9" />
                </svg>
              </div>
              <span className="block text-sm font-bold text-white/95 line-clamp-2 leading-relaxed font-sans">
                {title}
              </span>
              <div className="flex items-center justify-center gap-1.5 text-xs text-amber-200/80 font-sans">
                <span>•</span>
                <span>{discipline.label}</span>
                <span>•</span>
              </div>
            </div>
          </div>
        )}

        {/* Top-Start: Single Concise Format Pill */}
        <div className="absolute top-2.5 start-2.5 z-10">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold bg-[#111827]/75 backdrop-blur-md text-white border border-white/15">
            {isOnline ? (
              <>
                <Radio className="w-3 h-3 text-[#D4A15E]" />
                <span>آنلاین</span>
              </>
            ) : course.media_type === 'video' ? (
              <>
                <Video className="w-3 h-3 text-[#D4A15E]" />
                <span>ویدیویی</span>
              </>
            ) : (
              <>
                <Headphones className="w-3 h-3 text-[#D4A15E]" />
                <span>صوتی</span>
              </>
            )}
          </span>
        </div>

        {/* Top-End: Bookmark Icon Button */}
        <button
          type="button"
          onClick={handleBookmarkClick}
          className="absolute top-2.5 end-2.5 z-10 flex h-7 w-7 items-center justify-center rounded-md bg-black/60 text-white backdrop-blur-md border border-white/15 transition-transform duration-150 active:scale-90 [@media(hover:hover)]:hover:bg-black/80"
          title={bookmarkLabel}
          aria-label={bookmarkLabel}
          aria-pressed={bookmarked}
        >
          <Bookmark
            className={`h-3.5 w-3.5 ${
              bookmarked ? 'fill-[#6B94E8] text-[#6B94E8]' : 'text-white/90'
            }`}
          />
        </button>

        {/* Center Play Button: Direct Navigation to Classroom Theater */}
        <Link
          href={targetLearnHref}
          onClick={(e) => {
            e.stopPropagation();
            triggerTactileHaptic("thump");
          }}
          className="absolute inset-0 z-10 flex items-center justify-center bg-black/35 opacity-0 transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-300 ease-out focus-visible:opacity-100 [@media(hover:hover)]:group-hover:opacity-100 cursor-pointer"
          aria-label={enterButtonText || "ورود به قاعه الدرس"}
        >
          <span className="flex h-11 w-11 items-center justify-center rounded-full bg-white/95 text-[#1B3B6F] dark:bg-[#141518]/95 dark:text-[#6B94E8] dark:border dark:border-[#6B94E8]/50 transition-transform duration-200 hover:scale-110 active:scale-95 shadow-xl">
            <Play className="h-5 w-5 fill-current translate-x-0.5" />
          </span>
        </Link>
      </div>

        {/* Body Content Stack */}
      <div className="flex flex-col flex-1 p-4 pt-3.5 justify-between">
        {/* Course Title */}
        <div className="min-h-[48px] flex items-start overflow-hidden">
          <Link href={localizeHref(`/courses/${course.id}`)} className="group/title block w-full">
            <h3 className="line-clamp-2 text-[15px] sm:text-base font-bold text-[#111827] dark:text-zinc-100 leading-snug group-hover/title:text-[#1B3B6F] dark:group-hover/title:text-[#6B94E8] transition-colors">
              {title}
            </h3>
          </Link>
        </div>
      </div>

      {/* Card Footer: Pricing & Entrance Button */}
      <div className="border-t border-zinc-100 p-4 py-3 dark:border-zinc-800/80 flex items-center justify-between gap-2 shrink-0">
        <div className="min-w-0">
          {isFree ? (
            <span className="text-sm font-bold text-[#1B3B6F] dark:text-[#6B94E8] block">
              {dict.ui_free_endowment}
            </span>
          ) : (
            <span className="text-sm font-bold text-zinc-900 dark:text-zinc-100 font-num block tabular-nums">
              {price}
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <Button
            asChild
            variant="outline"
            size="sm"
            className="text-[13px] sm:text-sm font-bold hover:bg-[#1B3B6F] hover:text-white dark:hover:bg-[#6B94E8] dark:hover:text-[#0C0D0E] transition-[color,background-color,border-color,opacity,transform,box-shadow] group/btn"
          >
            <Link href={localizeHref(`/courses/${course.id}`)}>
              <span>{enterButtonText}</span>
              {currentLang === 'en' ? (
                <ArrowRight className="w-3.5 h-3.5 group-hover/btn:translate-x-1 transition-transform" />
              ) : (
                <ArrowLeft className="w-3.5 h-3.5 group-hover/btn:-translate-x-1 transition-transform" />
              )}
            </Link>
          </Button>
        </div>
      </div>
    </article>
  );
}

export default CourseCard;
