'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import {
  Disc,
  Play,
  Lock,
  Clock,
  Eye,
  ChevronDown,
  Layers,
} from 'lucide-react';
import { AudioCourse, toLocaleDigits } from '@/lib/data';
import { useLanguage } from '@/context/LanguageContext';
import { useAuth } from '@/context/AuthContext';
import { triggerTactileHaptic } from '@/lib/haptics';

interface CourseSyllabusAccordionProps {
  course: AudioCourse;
  chapters: any[];
  locChapters?: any[];
  isEnrolled: boolean;
  onRequestLogin?: (chapterIndex: number) => void;
  className?: string;
}

export function CourseSyllabusAccordion({
  course,
  chapters,
  locChapters,
  isEnrolled,
  onRequestLogin,
  className = '',
}: CourseSyllabusAccordionProps) {
  const { currentLang, dict, toLocale, localizeHref } = useLanguage();
  const { user, isAuthenticated } = useAuth();

  // Group chapters by season if course has defined seasons or chapters contain season information
  const seasonsMap = React.useMemo(() => {
    if (course.seasons && course.seasons.length > 0) {
      const sortedSeasons = [...course.seasons].sort((a, b) => a.order - b.order);
      return sortedSeasons.map((season, sIdx) => {
        const seasonChapters = chapters
          .map((ch, originalIdx) => ({ ch, originalIdx }))
          .filter(({ ch }) => ch.season_id === season.id || (!ch.season_id && sIdx === 0));
        return {
          id: season.id,
          title: season.title,
          chapters: seasonChapters,
        };
      });
    }

    const uniqueSeasonTitles = Array.from(new Set(chapters.map((ch) => ch.season_title).filter(Boolean)));
    if (uniqueSeasonTitles.length > 1) {
      return uniqueSeasonTitles.map((title, sIdx) => ({
        id: `season-${sIdx}`,
        title: title as string,
        chapters: chapters
          .map((ch, originalIdx) => ({ ch, originalIdx }))
          .filter(({ ch }) => ch.season_title === title),
      }));
    }

    return null;
  }, [course.seasons, chapters]);

  // Keep track of open seasons (first season open by default)
  const [openSeasonIds, setOpenSeasonIds] = useState<string[]>(() => {
    if (seasonsMap && seasonsMap.length > 0) {
      return [seasonsMap[0].id];
    }
    return [];
  });

  const toggleSeason = (seasonId: string) => {
    triggerTactileHaptic('tick');
    setOpenSeasonIds((prev) =>
      prev.includes(seasonId) ? prev.filter((id) => id !== seasonId) : [...prev, seasonId]
    );
  };

  const t = {
    title: dict.dash_courses_sessions_ready,
    session_unit: dict.course_unit_sessions,
    free_preview: dict.course_session_free,
    locked: dict.course_session_locked,
    enter_theater: dict.course_sticky_enter_btn,
  };

  const renderSessionRow = (ch: any, idx: number) => {
    const chTitle = locChapters?.[idx]?.title || ch.title_fa || ch.title || `جلسه ${idx + 1}`;
    const isSample = idx === 0 || ch.is_preview || ch.isFreePreview;
    const canPlay = isEnrolled || isSample;

    const sessionTargetHref =
      !user || !isAuthenticated
        ? localizeHref(`/login?redirect=${encodeURIComponent(`/courses/${course.id}/learn?chapter=${idx}`)}`)
        : localizeHref(`/courses/${course.id}/learn?chapter=${idx}`);

    return (
      <div
        key={ch.id || idx}
        className="p-3.5 sm:p-4 rounded-2xl border transition duration-200 flex items-center justify-between gap-4 bg-white dark:bg-[#141518] border-[#E5E7EB] dark:border-[#24262D] hover:border-[#1B3B6F]/40 dark:hover:border-[#6B94E8]/40"
      >
        <div className="flex items-center gap-3.5 min-w-0">
          {/* Play / Lock Action Button */}
          {canPlay ? (
            <Link
              href={sessionTargetHref}
              onClick={(e) => {
                triggerTactileHaptic('tick');
                if ((!user || !isAuthenticated) && onRequestLogin) {
                  e.preventDefault();
                  onRequestLogin(idx);
                }
              }}
              className="w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center shrink-0 transition shadow-xs cursor-pointer bg-zinc-100 dark:bg-[#1E2024] hover:bg-[#1B3B6F] hover:text-white dark:hover:bg-[#6B94E8] text-zinc-700 dark:text-zinc-300"
              title={isSample ? (dict.btn_sample_lecture_play || 'مشاهده جلسه رایگان') : (dict.course_sticky_enter_btn || 'مشاهده جلسه')}
              aria-label={`مشاهده جلسه ${idx + 1}`}
            >
              <Play className="w-4 h-4 fill-current translate-x-0.5 rtl:-translate-x-0.5" />
            </Link>
          ) : (
            <div
              className="w-9 h-9 sm:w-10 sm:h-10 rounded-full bg-zinc-100 dark:bg-[#1E2024] border border-zinc-200 dark:border-zinc-800 text-zinc-400 flex items-center justify-center shrink-0 select-none"
              title={t.locked}
            >
              <Lock className="w-4 h-4" />
            </div>
          )}

          {/* Session Index & Title */}
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="text-[11px] font-mono text-zinc-400">
                {t.session_unit} {toLocaleDigits(idx + 1, currentLang)}
              </span>

              {isSample && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#1B3B6F]/10 dark:bg-[#6B94E8]/15 text-[#1B3B6F] dark:text-[#6B94E8] border border-[#1B3B6F]/20 dark:border-[#6B94E8]/30 text-[11px] font-bold">
                  <Eye className="w-2.5 h-2.5" />
                  <span>{t.free_preview}</span>
                </span>
              )}

              {!canPlay && (
                <span className="text-[11px] font-mono text-zinc-400 hidden sm:inline">
                  • {t.locked}
                </span>
              )}
            </div>

            {canPlay ? (
              <Link
                href={sessionTargetHref}
                onClick={(e) => {
                  triggerTactileHaptic('tick');
                  if ((!user || !isAuthenticated) && onRequestLogin) {
                    e.preventDefault();
                    onRequestLogin(idx);
                  }
                }}
                className="block text-xs sm:text-sm font-bold text-zinc-900 dark:text-zinc-100 truncate pt-0.5 hover:text-[#1B3B6F] dark:hover:text-[#6B94E8] transition-colors"
              >
                {chTitle}
              </Link>
            ) : (
              <h3 className="text-xs sm:text-sm font-bold text-zinc-900 dark:text-zinc-100 truncate pt-0.5">
                {chTitle}
              </h3>
            )}
          </div>
        </div>

        {/* Duration */}
        <div className="flex items-center gap-3 shrink-0">
          <div className="flex items-center gap-1.5 text-xs font-mono text-zinc-400">
            <Clock className="w-3.5 h-3.5 text-zinc-400" />
            <span>{toLocaleDigits(ch.duration, currentLang)}</span>
          </div>
        </div>
      </div>
    );
  };

  return (
    <section aria-label="فهرست جلسات" className={`space-y-4 text-start ${className}`}>
      {/* Header Bar */}
      <div className="flex items-center justify-between pb-3 border-b border-[#E5E7EB] dark:border-[#24262D]">
        <div className="flex items-center gap-2">
          <Disc className="w-5 h-5 text-[#1B3B6F] dark:text-[#6B94E8]" />
          <h2 className="text-base sm:text-lg font-bold text-zinc-900 dark:text-zinc-100">
            {t.title}
          </h2>
        </div>

        <div className="flex items-center gap-2 text-xs font-mono">
          {seasonsMap && seasonsMap.length > 0 && (
            <span className="px-2.5 py-1 rounded-lg bg-zinc-100 dark:bg-[#18191D] border border-zinc-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-400 flex items-center gap-1.5">
              <Layers className="w-3.5 h-3.5 text-[#1B3B6F] dark:text-[#6B94E8]" />
              <span>{toLocale(seasonsMap.length)} سرفصل</span>
            </span>
          )}
          <span className="px-2.5 py-1 rounded-lg bg-zinc-100 dark:bg-[#18191D] border border-zinc-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-400">
            {toLocale(chapters.length)} {t.session_unit}
          </span>
        </div>
      </div>

      {/* Chapters / Sessions List */}
      {seasonsMap && seasonsMap.length > 0 ? (
        <div className="space-y-3">
          {seasonsMap.map((season, sIdx) => {
            const isOpen = openSeasonIds.includes(season.id);
            return (
              <div
                key={season.id}
                className="rounded-2xl border border-[#E5E7EB] dark:border-[#24262D] bg-[#FCFBF9] dark:bg-[#101113] overflow-hidden transition-colors"
              >
                {/* Season Accordion Header */}
                <button
                  type="button"
                  onClick={() => toggleSeason(season.id)}
                  className="w-full p-4 flex items-center justify-between gap-4 text-start hover:bg-zinc-100/50 dark:hover:bg-zinc-800/40 transition cursor-pointer"
                  aria-expanded={isOpen}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <span className="w-7 h-7 rounded-lg bg-[#1B3B6F]/10 dark:bg-[#6B94E8]/15 text-[#1B3B6F] dark:text-[#6B94E8] flex items-center justify-center font-bold text-xs font-num shrink-0">
                      {toLocale(sIdx + 1)}
                    </span>
                    <h3 className="text-sm sm:text-base font-bold text-zinc-900 dark:text-zinc-100 truncate">
                      {season.title}
                    </h3>
                  </div>

                  <div className="flex items-center gap-3 shrink-0">
                    <span className="text-xs font-mono text-zinc-500 bg-white dark:bg-zinc-800 px-2.5 py-1 rounded-lg border border-zinc-200 dark:border-zinc-700">
                      {toLocale(season.chapters.length)} {t.session_unit}
                    </span>
                    <ChevronDown
                      className={`w-4 h-4 text-zinc-500 transition-transform duration-200 ${
                        isOpen ? 'rotate-180' : ''
                      }`}
                    />
                  </div>
                </button>

                {/* Season Sessions Container */}
                {isOpen && (
                  <div className="p-3 sm:p-4 pt-1 space-y-2.5 border-t border-[#E5E7EB]/60 dark:border-[#24262D]/60 animate-in fade-in-50 duration-150">
                    {season.chapters.length === 0 ? (
                      <p className="text-xs text-zinc-400 py-3 text-center">
                        جلسه‌ای در این سرفصل ثبت نشده است.
                      </p>
                    ) : (
                      season.chapters.map(({ ch, originalIdx }) =>
                        renderSessionRow(ch, originalIdx)
                      )
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="space-y-2.5">
          {chapters.map((ch, idx) => renderSessionRow(ch, idx))}
        </div>
      )}
    </section>
  );
}
