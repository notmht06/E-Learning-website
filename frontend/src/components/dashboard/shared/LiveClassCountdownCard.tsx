'use client';

import React, { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { Radio, Clock, ArrowLeft, ExternalLink } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';
import { SCHOLAR_NAME } from '@/lib/constants';
import { normalizeIranianDigits } from '@/lib/iranValidation';
import { IRAN_TIMEZONE } from '@/lib/jalali';

interface EnrolledCourseLite {
  id: string;
  title_fa: string;
  schedule?: string;
  skyroom_url?: string;
  skyroomUrl?: string;
  course_type?: string;
}

interface LiveClassCountdownCardProps {
  enrolledCourses: EnrolledCourseLite[];
}

function resolveTargetWeekdayAndHour(schedule?: string): { jsDay: number; hour: number; minute: number } {
  const sched = schedule || 'چهارشنبه‌ها ساعت ۱۸:۰۰';
  const schedNorm = sched.replace(/[\s\u200c]+/g, '');
  // JS getDay(): 0=Sun, 1=Mon, 2=Tue, 3=Wed, 4=Thu, 5=Fri, 6=Sat
  let jsDay = 3; // default Wednesday (چهارشنبه)
  if (schedNorm.includes('یکشنبه')) jsDay = 0;
  else if (schedNorm.includes('دوشنبه')) jsDay = 1;
  else if (schedNorm.includes('سهشنبه')) jsDay = 2;
  else if (schedNorm.includes('چهارشنبه')) jsDay = 3;
  else if (schedNorm.includes('پنجشنبه')) jsDay = 4;
  else if (schedNorm.includes('جمعه')) jsDay = 5;
  else if (schedNorm.includes('شنبه')) jsDay = 6;

  // Extract HH:MM if present
  const normalized = normalizeIranianDigits(sched);
  const match = normalized.match(/(\d{1,2}):(\d{2})/);
  const hour = match ? Math.min(23, Math.max(0, parseInt(match[1], 10))) : 18;
  const minute = match ? Math.min(59, Math.max(0, parseInt(match[2], 10))) : 0;

  return { jsDay, hour, minute };
}

const TEHRAN_JS_DAY_MAP: Record<string, number> = {
  Sun: 0,
  Mon: 1,
  Tue: 2,
  Wed: 3,
  Thu: 4,
  Fri: 5,
  Sat: 6,
};

function getNextOccurrenceMs(jsDay: number, hour: number, minute: number): number {
  const now = new Date();
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: IRAN_TIMEZONE,
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: 'numeric',
    minute: 'numeric',
    second: 'numeric',
    hour12: false,
    weekday: 'short',
  }).formatToParts(now);

  let y = now.getUTCFullYear();
  let m = now.getUTCMonth() + 1;
  let d = now.getUTCDate();
  let curH = 0;
  let curM = 0;
  let curS = 0;
  let curJsDay = now.getUTCDay();

  for (const p of parts) {
    if (p.type === 'year') y = parseInt(p.value, 10);
    else if (p.type === 'month') m = parseInt(p.value, 10);
    else if (p.type === 'day') d = parseInt(p.value, 10);
    else if (p.type === 'hour') curH = parseInt(p.value, 10) % 24;
    else if (p.type === 'minute') curM = parseInt(p.value, 10);
    else if (p.type === 'second') curS = parseInt(p.value, 10);
    else if (p.type === 'weekday') curJsDay = TEHRAN_JS_DAY_MAP[p.value] ?? curJsDay;
  }

  let diffDays = (jsDay - curJsDay + 7) % 7;
  const currentSecOfDay = curH * 3600 + curM * 60 + curS;
  const targetSecOfDay = hour * 3600 + minute * 60;
  if (diffDays === 0 && currentSecOfDay >= targetSecOfDay) {
    diffDays = 7;
  }

  // Asia/Tehran is permanently UTC+03:30 (210 minutes, no DST)
  return Date.UTC(y, m - 1, d + diffDays, hour, minute, 0, 0) - 210 * 60 * 1000;
}

export function LiveClassCountdownCard({ enrolledCourses }: LiveClassCountdownCardProps) {
  const { toLocale, localizeHref } = useLanguage();
  const { courses } = useData();

  const nextCourse = useMemo(() => {
    const enrolledOnline = enrolledCourses.filter((c) => c.course_type === 'online' || Boolean(c.schedule));
    const academyOnline = Object.values(courses).filter((c) => c.course_type === 'online' || Boolean(c.schedule));
    const candidates = enrolledOnline.length > 0 ? enrolledOnline : academyOnline;

    if (candidates.length > 0) {
      let best = candidates[0];
      let bestMs = Infinity;
      for (const c of candidates) {
        const { jsDay, hour, minute } = resolveTargetWeekdayAndHour(c.schedule);
        const ms = getNextOccurrenceMs(jsDay, hour, minute);
        if (ms < bestMs) {
          bestMs = ms;
          best = c;
        }
      }
      return best;
    }

    return {
      id: 'course-falsafe-asfar-1',
      title_fa: 'دوره خارج شرح اسفار اربعه ملاصدرا',
      schedule: 'چهارشنبه‌ها ساعت ۱۸:۰۰',
    };
  }, [enrolledCourses, courses]);

  const { jsDay, hour, minute } = useMemo(
    () => resolveTargetWeekdayAndHour(nextCourse.schedule),
    [nextCourse.schedule]
  );

  const [remaining, setRemaining] = useState({ days: 0, hours: 0, minutes: 0, seconds: 0 });

  useEffect(() => {
    const update = () => {
      const targetMs = getNextOccurrenceMs(jsDay, hour, minute);
      const diff = Math.max(0, targetMs - Date.now());
      const totalSec = Math.floor(diff / 1000);
      setRemaining({
        days: Math.floor(totalSec / 86400),
        hours: Math.floor((totalSec % 86400) / 3600),
        minutes: Math.floor((totalSec % 3600) / 60),
        seconds: totalSec % 60,
      });
    };

    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, [jsDay, hour, minute]);

  const skyroom = nextCourse.skyroom_url || nextCourse.skyroomUrl;
  const countdownItems = [
    { label: 'روز', value: remaining.days },
    { label: 'ساعت', value: remaining.hours },
    { label: 'دقیقه', value: remaining.minutes },
    { label: 'ثانیه', value: remaining.seconds },
  ];

  return (
    <div className="rounded-[24px] bg-[#FBF0EB] dark:bg-[#241B16] border border-[#B85D36]/25 dark:border-[#E08A63]/25 p-5 sm:p-6 flex flex-col md:flex-row md:items-center justify-between gap-4 sm:gap-5 text-start">
      <div className="space-y-2 min-w-0 flex-1">
        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#B85D36]/12 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] text-xs font-bold leading-none">
          <Radio className="w-3.5 h-3.5 shrink-0" />
          <span>جلسه زنده پیش‌رو</span>
        </div>

        <h2 className="text-sm sm:text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2] truncate">
          {nextCourse.title_fa}
        </h2>

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[#6E655F] dark:text-[#D5CEC6]">
          <span className="inline-flex items-center gap-1.5 leading-none">
            <Clock className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
            <span>{nextCourse.schedule || 'چهارشنبه‌ها ساعت ۱۸:۰۰'}</span>
          </span>
          <span>•</span>
          <span>با حضور {SCHOLAR_NAME}</span>
        </div>
      </div>

      {/* Live Countdown + Action */}
      <div className="flex flex-wrap items-center justify-between md:justify-end gap-3 sm:gap-4 w-full md:w-auto shrink-0">
        <div className="flex items-center gap-2" dir="ltr">
          {countdownItems.map((unit) => (
            <div
              key={unit.label}
              className="w-14 py-2 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] text-center shadow-2xs"
            >
              <span className="block text-sm sm:text-base font-bold text-[#B85D36] dark:text-[#E08A63] font-num tabular-nums leading-tight">
                {toLocale(String(unit.value).padStart(2, '0'))}
              </span>
              <span className="block text-[11px] text-[#6E655F] dark:text-[#A89F96] mt-0.5">
                {unit.label}
              </span>
            </div>
          ))}
        </div>

        {skyroom ? (
          <a
            href={skyroom}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center justify-center gap-2 px-4 py-2.5 min-h-[40px] rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs sm:text-[13px] font-bold leading-none shadow-xs transition-colors active:scale-95 touch-manipulation focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50 shrink-0"
          >
            <span>ورود به کلاس</span>
            <ExternalLink className="w-3.5 h-3.5 shrink-0" />
          </a>
        ) : (
          <Link
            href={localizeHref(`/courses/${nextCourse.id}/learn`)}
            className="inline-flex items-center justify-center gap-2 px-4 py-2.5 min-h-[40px] rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs sm:text-[13px] font-bold leading-none shadow-xs transition-colors active:scale-95 touch-manipulation focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50 shrink-0"
          >
            <span>ورود به کلاس</span>
            <ArrowLeft className="w-3.5 h-3.5 shrink-0" />
          </Link>
        )}
      </div>
    </div>
  );
}
