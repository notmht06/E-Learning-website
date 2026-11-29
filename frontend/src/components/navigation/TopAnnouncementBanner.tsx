'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { ArrowLeft, X } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';

export function TopAnnouncementBanner() {
  const { currentLang, isRtl, localizeHref } = useLanguage();
  const { siteConfig } = useData();
  const [isVisible, setIsVisible] = useState(true);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const isDismissed = sessionStorage.getItem('zan_dismissed_top_announcement');
      if (isDismissed === 'true') {
        setIsVisible(false);
      }
    }
  }, []);

  const handleDismiss = () => {
    setIsVisible(false);
    if (typeof window !== 'undefined') {
      sessionStorage.setItem('zan_dismissed_top_announcement', 'true');
    }
  };

  if (!isVisible) return null;
  if (siteConfig?.announcement_bar_active === false) return null;

  const content = {
    fa: {
      badge: 'اطلاعیه رسمی',
      message: siteConfig?.announcement_bar_text || 'آغاز ثبت‌نام ترم جدید درس خارج اسفار اربعه و مبانی حکمت صدرایی (سال تحصیلی ۱۴۰۵-۱۴۰۶)',
      action: 'مشاهده دوره',
    },
    ar: {
      badge: 'إعلان علمي',
      message: 'بدء التسجيل للفصل الجديد في مباحث الحكمة المتعالية وشرح الأسفار الأربعة',
      action: 'عرض الدورة',
    },
    en: {
      badge: 'Official',
      message: 'Registration Open: Advanced Course in Transcendent Wisdom & Asfar al-Arba\'ah (Academic Year 2026-2027)',
      action: 'View Course',
    },
  }[currentLang] || {
    badge: 'اطلاعیه رسمی',
    message: siteConfig?.announcement_bar_text || 'آغاز ثبت‌نام ترم جدید درس خارج اسفار اربعه و مبانی حکمت صدرایی',
    action: 'مشاهده دوره',
  };

  return (
    <aside
      aria-label="Top Announcement"
      className="relative z-50 bg-[#16120F] dark:bg-[#0A0B0C] border-b border-[#B85D36]/35 text-[#F7F4EF] py-2 px-3 sm:px-6 transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-300"
    >
      <div className="max-w-6xl mx-auto flex items-center justify-between gap-3 text-xs">
        {/* Left Side: Announcement Text (Badge rendered only if provided) */}
        <div className="flex items-center gap-2.5 min-w-0 flex-1">
          {content.badge ? (
            <span className="hidden sm:inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#B85D36]/25 text-[#E8B874] border border-[#B85D36]/40 text-[11px] font-bold shrink-0">
              <span>{content.badge}</span>
            </span>
          ) : null}

          <p className="truncate text-zinc-200 text-[11px] sm:text-xs">
            {content.message}
          </p>
        </div>

        {/* Right Side: Action Link (if provided) + Close Button */}
        <div className="flex items-center gap-2 sm:gap-4 shrink-0">
          {content.action ? (
            <Link
              href={localizeHref('/courses/course-falsafe-asfar-1')}
              className="inline-flex items-center gap-1.5 font-bold text-[#E8B874] hover:text-white transition-all duration-200 text-[11px] sm:text-xs active:scale-95 group px-2 py-0.5 rounded-lg hover:bg-white/5"
            >
              <span>{content.action}</span>
              <ArrowLeft className={`w-3.5 h-3.5 transition-transform group-hover:-translate-x-0.5 ${isRtl ? 'rotate-0' : 'rotate-180'}`} />
            </Link>
          ) : null}

          <button
            type="button"
            onClick={handleDismiss}
            aria-label="Dismiss announcement"
            className="p-1 rounded-full text-zinc-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </aside>
  );
}
