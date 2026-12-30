'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { motion, useReducedMotion } from 'motion/react';
import {
  Calendar as CalendarIcon,
  Radio,
  Clock,
  User,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Sparkles,
  BookOpen,
  Play,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';

import {
  PERSIAN_WEEKDAY_SHORT,
  toPersianDigits,
  gregorianToJalali,
  generateJalaliMonthGrid,
} from '@/lib/jalali';
import { SCHOLAR_NAME } from '@/lib/constants';

export interface OnlineClassSession {
  id: string;
  courseId: string;
  courseTitle: string;
  sessionTopic: string;
  schedule: string;
  dayOfWeekIndex: number; // 0 = شنبه, ..., 6 = جمعه
  dayOfWeekName: string;
  timeStr: string;
  skyroomUrl?: string;
  isToday?: boolean;
}

interface OnlineClassesCalendarCardProps {
  enrolledCourses: Array<{
    id: string;
    title_fa: string;
    schedule?: string;
    skyroom_url?: string;
    skyroomUrl?: string;
    course_type?: string;
  }>;
}

export function OnlineClassesCalendarCard({ enrolledCourses }: OnlineClassesCalendarCardProps) {
  const { dict, toLocale, localizeHref } = useLanguage();
  const todayInfo = gregorianToJalali(new Date());

  const [activeYear, setActiveYear] = useState<number>(todayInfo.year);
  const [activeMonth, setActiveMonth] = useState<number>(todayInfo.month);
  const [selectedDateStr, setSelectedDateStr] = useState<string | null>(null);
  const [isEnteringLive, setIsEnteringLive] = useState<string | null>(null);
  const reduceMotion = useReducedMotion() ?? false;

  const monthGrid = generateJalaliMonthGrid(activeYear, activeMonth);

  // Strictly show enrolled online courses that have a real schedule (never leak catalog or offline courses)
  const onlineCourses = enrolledCourses.filter(
    (c) => c.course_type === 'online' && Boolean(c.schedule?.trim())
  );

  const sessions: OnlineClassSession[] = onlineCourses.map((c) => {
    const sched = (c.schedule || '').trim();
    const schedNorm = sched.replace(/[\s\u200c]+/g, '');
    let dayIdx = 2; // Default Monday (دوشنبه)
    let dayName = 'دوشنبه';

    if (schedNorm.includes('یکشنبه')) {
      dayIdx = 1;
      dayName = 'یکشنبه';
    } else if (schedNorm.includes('دوشنبه')) {
      dayIdx = 2;
      dayName = 'دوشنبه';
    } else if (schedNorm.includes('سهشنبه')) {
      dayIdx = 3;
      dayName = 'سه‌شنبه';
    } else if (schedNorm.includes('چهارشنبه')) {
      dayIdx = 4;
      dayName = 'چهارشنبه';
    } else if (schedNorm.includes('پنجشنبه')) {
      dayIdx = 5;
      dayName = 'پنجشنبه';
    } else if (schedNorm.includes('جمعه')) {
      dayIdx = 6;
      dayName = 'جمعه';
    } else if (schedNorm.includes('شنبه')) {
      dayIdx = 0;
      dayName = 'شنبه';
    }

    const isToday = todayInfo.dayOfWeekIndex === dayIdx;

    return {
      id: `session-${c.id}`,
      courseId: c.id,
      courseTitle: c.title_fa,
      sessionTopic: '',
      schedule: sched,
      dayOfWeekIndex: dayIdx,
      dayOfWeekName: dayName,
      timeStr: sched.match(/\d+:\d+/)?.[0] ? toPersianDigits(sched.match(/\d+:\d+/)![0]) : '۱۸:۰۰',
      isToday,
    };
  });

  const handleEnterSkyroom = async (courseId: string) => {
    setIsEnteringLive(courseId);
    try {
      const { apiClient } = await import('@/services/apiClient');
      const ticket = await apiClient.courses.getLiveAccess(courseId);
      if (ticket?.skyroom_url) {
        window.open(ticket.skyroom_url, '_blank', 'noopener,noreferrer');
      }
    } catch (err) {
      console.error('Failed to fetch authenticated live room ticket:', err);
    } finally {
      setIsEnteringLive(null);
    }
  };

  const prevMonth = () => {
    if (activeMonth === 1) {
      setActiveMonth(12);
      setActiveYear((y) => y - 1);
    } else {
      setActiveMonth((m) => m - 1);
    }
  };

  const nextMonth = () => {
    if (activeMonth === 12) {
      setActiveMonth(1);
      setActiveYear((y) => y + 1);
    } else {
      setActiveMonth((m) => m + 1);
    }
  };

  // Find sessions matching selected day (or all sessions if no specific day is selected)
  const selectedDayObj = selectedDateStr
    ? monthGrid.days.find((d) => d?.jalaliStr === selectedDateStr)
    : null;
  const isPastSelectedDate = Boolean(
    selectedDayObj &&
      (activeYear < todayInfo.year ||
        (activeYear === todayInfo.year &&
          (activeMonth < todayInfo.month ||
            (activeMonth === todayInfo.month && selectedDayObj.dayNumber < todayInfo.day))))
  );
  const displaySessions = selectedDayObj
    ? sessions.filter((s) => s.dayOfWeekIndex === selectedDayObj.dayOfWeekIndex)
    : sessions;

  return (
    <div className="surface-card rounded-[24px] p-5 sm:p-6 space-y-6 text-start">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-4 border-b border-[#E6DFD5]/80 dark:border-[#2A2622]">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-[#B85D36] dark:bg-[#E08A63]" />
            <span className="text-[11px] font-mono font-bold text-[#B85D36] dark:text-[#E08A63]">
              کلاس‌های برخط اسکای‌روم و تقویم آموزشی
            </span>
          </div>
          <h3 className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            برنامه زمانی نشست‌های زنده و جلسات پیش‌رو
          </h3>
        </div>

        <div className="flex items-center gap-2 self-stretch sm:self-auto justify-between sm:justify-end">
          <span className="text-xs sm:text-[13px] font-bold font-num tabular-nums text-[#6E655F] dark:text-[#A89F96]">
            {monthGrid.monthName} {toPersianDigits(activeYear)}
          </span>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={prevMonth}
              aria-label="ماه قبل"
              className="w-9 h-9 rounded-lg surface-inset text-[#6E655F] dark:text-[#A89F96] hover:text-[#B85D36] dark:hover:text-[#E08A63] flex items-center justify-center transition-colors cursor-pointer touch-manipulation focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
              title="ماه قبل"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={nextMonth}
              aria-label="ماه بعد"
              className="w-9 h-9 rounded-lg surface-inset text-[#6E655F] dark:text-[#A89F96] hover:text-[#B85D36] dark:hover:text-[#E08A63] flex items-center justify-center transition-colors cursor-pointer touch-manipulation focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
              title="ماه بعد"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Side (5 cols): Interactive Jalali Calendar */}
        <div className="lg:col-span-5 p-4 rounded-[20px] surface-inset border border-[#E6DFD5]/60 dark:border-[#2A2622] space-y-3">
          <div className="flex items-center justify-between text-xs font-bold text-zinc-800 dark:text-zinc-200 pb-1">
            <span className="flex items-center gap-1.5">
              <CalendarIcon className="w-3.5 h-3.5 text-[#B85D36]" />
              <span>تقویم شمسی ماه</span>
            </span>
            <button
              type="button"
              onClick={() => {
                setActiveYear(todayInfo.year);
                setActiveMonth(todayInfo.month);
                setSelectedDateStr(null);
              }}
              className="text-[11px] font-num font-bold text-[#B85D36] dark:text-[#E08A63] rounded-lg border border-transparent px-2 py-1 transition-colors duration-200 hover:border-[#B85D36]/40 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/40 dark:hover:bg-[#E08A63]/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35 cursor-pointer"
              title="بازگشت به امروز"
            >
              امروز: {toPersianDigits(todayInfo.day)} {todayInfo.monthName}
            </button>
          </div>

          {/* Weekday headers */}
          <div className="grid grid-cols-7 gap-1 text-center font-bold text-[11px] text-zinc-400 pb-1 border-b border-zinc-200/50 dark:border-zinc-800">
            {PERSIAN_WEEKDAY_SHORT.map((wd) => (
              <span key={wd}>{wd}</span>
            ))}
          </div>

          {/* Month day matrix */}
          <motion.div
            key={`${activeYear}-${activeMonth}`}
            initial={reduceMotion ? false : { opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.18, ease: [0.16, 1, 0.3, 1] }}
            className="grid grid-cols-7 gap-1 text-center text-xs"
          >
            {monthGrid.days.map((d, idx) => {
              if (!d) {
                return <div key={`empty-${idx}`} className="h-8" />;
              }

              const isSelected = selectedDateStr === d.jalaliStr;
              const isPastCell =
                activeYear < todayInfo.year ||
                (activeYear === todayInfo.year &&
                  (activeMonth < todayInfo.month ||
                    (activeMonth === todayInfo.month && d.dayNumber < todayInfo.day)));
              const hasSessionOnThisWeekday = sessions.some((s) => s.dayOfWeekIndex === d.dayOfWeekIndex);

              return (
                <button
                  key={d.jalaliStr}
                  type="button"
                  onClick={() =>
                    setSelectedDateStr((prev) => (prev === d.jalaliStr ? null : d.jalaliStr))
                  }
                  className={`h-8 rounded-xl font-num tabular-nums text-xs transition-all duration-150 ease-out active:scale-95 cursor-pointer flex flex-col items-center justify-center relative ${
                    isSelected
                      ? 'bg-[#B85D36] text-white font-bold shadow-xs'
                      : d.isToday
                      ? 'border border-[#B85D36] text-[#B85D36] font-bold bg-white dark:bg-zinc-900'
                      : 'hover:bg-zinc-200/60 dark:hover:bg-zinc-800 text-zinc-700 dark:text-zinc-300'
                  }`}
                >
                  <span>{toPersianDigits(d.dayNumber)}</span>
                  {hasSessionOnThisWeekday && (
                    <span
                      className={`w-1 h-1 rounded-full ${
                        isSelected
                          ? 'bg-amber-200'
                          : isPastCell
                          ? 'bg-[#C58B43]'
                          : 'bg-emerald-500'
                      }`}
                    />
                  )}
                </button>
              );
            })}
          </motion.div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-zinc-200/60 dark:border-zinc-800 text-[11px] text-zinc-500">
            <div className="flex items-center gap-3">
              <span className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                <span>کلاس زنده</span>
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-[#C58B43]" />
                <span>آرشیو ضبط‌شده</span>
              </span>
            </div>
            <span>کلیک روی روز برای جزئیات</span>
          </div>
        </div>

        {/* Right Side (7 cols): Upcoming Live Sessions List */}
        <div className="lg:col-span-7 space-y-3">
          <div className="flex items-center justify-between pb-1">
            <span className="text-xs font-bold text-zinc-700 dark:text-zinc-300">
              نشست‌های برنامه‌ریزی‌شده
            </span>
            <span className="text-[11px] font-num text-zinc-500">
              {toPersianDigits(displaySessions.length)} جلسه فعال
            </span>
          </div>

          {displaySessions.length === 0 ? (
            <div className="p-8 text-center rounded-[20px] surface-inset border border-[#E6DFD5]/60 dark:border-[#2A2622] space-y-3">
              <p className="text-xs text-[#6E655F] dark:text-[#A89F96]">
                {onlineCourses.length === 0
                  ? 'در حال حاضر در هیچ کلاس برخط (اسکای‌روم) زمان‌بندی‌شده‌ای ثبت‌نام نکرده‌اید.'
                  : 'در این تاریخ کلاسی زمان‌بندی نشده است. می‌توانید سایر روزها را انتخاب فرمایید.'}
              </p>
              {onlineCourses.length === 0 ? (
                <Link
                  href={localizeHref('/courses')}
                  className="inline-flex items-center px-3.5 py-1.5 rounded-xl bg-[#FBF0EB] text-[#B85D36] text-xs font-bold hover:bg-[#F3E1D7] transition"
                >
                  مشاهده دوره‌های آموزشی
                </Link>
              ) : selectedDateStr ? (
                <button
                  type="button"
                  onClick={() => setSelectedDateStr(null)}
                  className="px-3.5 py-1.5 rounded-xl bg-[#FBF0EB] text-[#B85D36] text-xs font-bold hover:bg-[#F3E1D7] transition cursor-pointer"
                >
                  مشاهده همه جلسات
                </button>
              ) : null}
            </div>
          ) : (
            displaySessions.map((session) => (
              <div
                key={session.id}
                className={`p-4 rounded-[20px] border transition-all ${
                  session.isToday
                    ? 'bg-emerald-950/15 dark:bg-emerald-950/25 border-emerald-700/35'
                    : 'surface-card-interactive'
                }`}
              >
                <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
                  <div className="space-y-1.5 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      {isPastSelectedDate ? (
                        <span className="px-2 py-0.5 rounded-md bg-[#C58B43]/15 text-[#8A532B] dark:text-[#E8B874] font-bold text-[11px]">
                          آرشیو ضبط‌شده
                        </span>
                      ) : session.isToday ? (
                        <span className="px-2 py-0.5 rounded-md bg-emerald-500/20 text-emerald-700 dark:text-emerald-400 font-bold text-[11px]">
                          جلسه امروز
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-md bg-[#B85D36]/15 text-[#B85D36] dark:text-[#E08A63] font-medium text-[11px]">
                          نشست آتی
                        </span>
                      )}
                      <span className="text-xs font-bold text-zinc-900 dark:text-zinc-100 truncate">
                        {session.courseTitle}
                      </span>
                    </div>

                    {session.sessionTopic ? (
                      <p className="text-xs text-zinc-600 dark:text-zinc-300 font-medium line-clamp-1">
                        موضوع: {session.sessionTopic}
                      </p>
                    ) : null}

                    <div className="flex flex-wrap items-center gap-3 text-[11px] text-zinc-500 dark:text-zinc-400 font-num">
                      <span className="flex items-center gap-1">
                        <Clock className="w-3.5 h-3.5 text-[#B85D36]" />
                        <span>{session.schedule}</span>
                      </span>
                      <span>•</span>
                      <span className="flex items-center gap-1">
                        <User className="w-3.5 h-3.5 text-zinc-400" />
                        <span>{SCHOLAR_NAME}</span>
                      </span>
                    </div>
                  </div>

                  {/* Direct Skyroom Entrance OR Recorded Replay Link for Past Dates */}
                  {isPastSelectedDate ? (
                    <Link
                      href={localizeHref(`/courses/${session.courseId}/learn`)}
                      className="w-full sm:w-auto px-4 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white font-bold text-xs shadow-xs active:scale-95 transition flex items-center justify-center gap-1.5 cursor-pointer shrink-0"
                    >
                      <Play className="w-3.5 h-3.5 fill-current" />
                      <span>مشاهده بازپخش آفلاین</span>
                    </Link>
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleEnterSkyroom(session.courseId)}
                      disabled={isEnteringLive === session.courseId}
                      className="w-full sm:w-auto px-4 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 disabled:opacity-50 text-white font-bold text-xs shadow-xs active:scale-95 transition flex items-center justify-center gap-1.5 cursor-pointer shrink-0"
                    >
                      <Radio className="w-3.5 h-3.5 text-emerald-300" />
                      <span>
                        {isEnteringLive === session.courseId
                          ? 'دریافت توکن ورود...'
                          : 'ورود مستقیم به کلاس'}
                      </span>
                      <ExternalLink className="w-3 h-3 opacity-70" />
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
