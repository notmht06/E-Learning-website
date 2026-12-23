'use client';

import React from 'react';
import Link from 'next/link';
import { useLanguage } from '@/context/LanguageContext';
import { CheckCircle2, Play, ShoppingBag, ArrowUpRight, Disc, Radio, AlertCircle } from 'lucide-react';

interface EnrollmentCardProps {
  courseId: string;
  price: string;
  isEnrolled: boolean;
  isLoading: boolean;
  error?: string | null;
  driveFolderId?: string;
  telegramUrl?: string;
  courseType?: 'offline' | 'online';
  schedule?: string;
  capacity?: number;
  enrolledCount?: number;
  skyroomUrl?: string;
  onEnroll: () => void;
  dict: Record<string, string>;
  currentLang: string;
}

export function CourseEnrollmentCard({
  courseId,
  price,
  isEnrolled,
  isLoading,
  error,
  driveFolderId,
  telegramUrl,
  courseType,
  schedule,
  capacity,
  enrolledCount,
  skyroomUrl,
  onEnroll,
  dict,
  currentLang,
}: EnrollmentCardProps) {
  const { localizeHref } = useLanguage();
  const [isEnteringLive, setIsEnteringLive] = React.useState(false);

  const handleEnterLiveSkyroom = async () => {
    setIsEnteringLive(true);
    try {
      const { apiClient } = await import('@/services/apiClient');
      const ticket = await apiClient.courses.getLiveAccess(courseId);
      if (ticket?.skyroom_url) {
        window.open(ticket.skyroom_url, '_blank', 'noopener,noreferrer');
        return;
      }
    } catch (err) {
      console.debug('Failed to fetch authenticated live access ticket, falling back to static URL:', err);
    } finally {
      setIsEnteringLive(false);
    }
    if (skyroomUrl) {
      window.open(skyroomUrl, '_blank', 'noopener,noreferrer');
    }
  };

  const driveHref = driveFolderId
    ? `https://drive.google.com/drive/folders/${driveFolderId}`
    : 'https://drive.google.com/drive/folders/1sUP_2GUpJsDLK1dRkXw4Vu065y9bza30?usp=sharing';

  return (
    <aside aria-label="ثبت‌نام دوره" className="lg:col-span-4 bg-white dark:bg-[#181614] border border-zinc-200 dark:border-zinc-800 rounded-xl p-6 space-y-6 shadow-xs sticky top-24">
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs sm:text-sm text-zinc-500 block font-bold">{dict.course_tuition_label}</span>
          {courseType === 'online' && (
            <span className="px-2.5 py-0.5 rounded-full bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-[11px] font-bold text-emerald-700 dark:text-emerald-300 flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
              <span>کلاس آنلاین اسکای‌روم</span>
            </span>
          )}
        </div>
        <div className="flex items-baseline gap-2">
          <span className="text-2xl font-bold text-[#B85D36] dark:text-[#E08A63] font-num">{price}</span>
        </div>
      </div>

      {schedule && (
        <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-600/20 text-xs text-[#B85D36] dark:text-[#E08A63] space-y-1">
          <span className="font-bold block">زمان برگزاری کلاس آنلاین:</span>
          <span className="leading-relaxed">{schedule}</span>
        </div>
      )}

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 text-rose-700 dark:text-rose-300 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {isEnrolled ? (
        <div className="space-y-3">
          <div className="p-3.5 rounded-xl bg-[#B85D36]/10 border border-[#B85D36]/20 text-[#B85D36] dark:text-[#E08A63] text-xs sm:text-sm font-bold flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
            <span>{dict.course_enrolled_all_sessions}</span>
          </div>

          {courseType === 'online' && (skyroomUrl || isEnrolled) && (
            <button
              type="button"
              onClick={handleEnterLiveSkyroom}
              disabled={isEnteringLive}
              className="w-full py-3 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-bold text-xs sm:text-sm shadow-xs active:scale-95 transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-60"
            >
              <Radio className="w-4 h-4 text-emerald-300" />
              <span>{isEnteringLive ? 'درحال اتصال به وب‌سرویس اسکای‌روم...' : dict.course_enter_live_skyroom}</span>
            </button>
          )}

          <Link
            href={localizeHref(`/courses/${courseId}/learn`)}
            className="w-full py-3 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white font-bold text-xs sm:text-sm shadow-xs active:scale-95 transition flex items-center justify-center gap-2 cursor-pointer"
          >
            <Play className="w-4 h-4 fill-current" />
            <span>{dict.course_enter_player_archive}</span>
          </Link>
        </div>
      ) : (
        <button
          type="button"
          onClick={onEnroll}
          disabled={isLoading}
          className="w-full py-3 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white font-bold text-xs sm:text-sm shadow-xs active:scale-95 transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-60"
        >
          <ShoppingBag className="w-4 h-4" />
          <span>{isLoading ? 'در حال ثبت‌نام...' : (dict.course_enroll_btn)}</span>
        </button>
      )}

      <div className="space-y-3 pt-4 border-t border-zinc-100 dark:border-zinc-800 text-xs sm:text-sm text-zinc-500 dark:text-zinc-400">
        <div className="flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
          <span>{dict.hero_feature_stream}</span>
        </div>
        <div className="flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
          <span>{dict.course_direct_interaction}</span>
        </div>
      </div>

      <div className="space-y-2 pt-4 border-t border-zinc-100 dark:border-zinc-800 text-start">
        <span className="text-[11px] font-mono text-zinc-400 block font-bold">مخازن رسمی صوت‌های درس:</span>
        <div className="flex flex-col gap-2">
          <a
            href={driveHref}
            target="_blank"
            rel="noopener noreferrer"
            className="px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-800/80 border border-zinc-200 dark:border-zinc-700/60 text-xs font-bold text-zinc-700 dark:text-zinc-200 hover:border-[#B85D36] hover:text-[#B85D36] flex items-center justify-between transition"
          >
            <span className="flex items-center gap-2">
              <Disc className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
              <span>پوشه صوت‌های دوره در گوگل درایو</span>
            </span>
            <ArrowUpRight className="w-3.5 h-3.5 text-zinc-400" />
          </a>
          {telegramUrl && (
            <a
              href={telegramUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-800/80 border border-zinc-200 dark:border-zinc-700/60 text-xs font-bold text-zinc-700 dark:text-zinc-200 hover:border-[#B85D36] hover:text-[#B85D36] flex items-center justify-between transition"
            >
              <span className="flex items-center gap-2">
                <Radio className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
                <span>
                  مشاهده در کانال تلگرام{' '}
                  <bdi dir="ltr" className="font-mono inline-block">(@AlNajmosageb313)</bdi>
                </span>
              </span>
              <ArrowUpRight className="w-3.5 h-3.5 text-zinc-400" />
            </a>
          )}
        </div>
      </div>
    </aside>
  );
}
