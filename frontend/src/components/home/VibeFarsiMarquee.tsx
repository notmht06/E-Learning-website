'use client';

import React from 'react';
import { Layers, Headphones, BookOpen, Award } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';

export function VibeFarsiMarquee() {
  const { dict, toLocale } = useLanguage();

  const stats = [
    {
      num: dict.hero_stat_1_num || `+${toLocale('2,000')}`,
      label: dict.hero_stat_1_title || 'فایل‌های دروس و متون',
      icon: <Headphones className="w-4 h-4 shrink-0" />,
    },
    {
      num: dict.hero_stat_3_num || `${toLocale(100)}٪`,
      label: dict.hero_stat_3_title || 'متون منقح و تقریرات جلسات',
      icon: <BookOpen className="w-4 h-4 shrink-0" />,
    },
    {
      num: dict.hero_stat_2_num || `${toLocale(8)} رشته تخصصی`,
      label: dict.hero_stat_2_title || 'منطق، فلسفه، عرفان، اصول، فقه، تفسیر و...',
      icon: <Layers className="w-4 h-4 shrink-0" />,
    },
    {
      num: dict.hero_stat_4_num || `+${toLocale(25)} سال`,
      label: dict.hero_stat_4_title || 'کرسی تدریس دروس خارج و سطوح عالی',
      icon: <Award className="w-4 h-4 shrink-0" />,
    },
  ];

  return (
    <section className="w-full py-4">
      {/* 4 Soft Elevated Tonal Stat Cards */}
      <div className="max-w-5xl mx-auto px-4 sm:px-6">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-start">
          {stats.map((st, idx) => (
            <div
              key={idx}
              className="p-4 sm:p-5 rounded-[20px] surface-card flex items-start gap-3"
            >
              <div className="w-9 h-9 rounded-xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center shrink-0 mt-0.5">
                {st.icon}
              </div>
              <div className="space-y-0.5 min-w-0">
                <span className="block text-base sm:text-lg font-extrabold text-[#1F1A17] dark:text-[#FAF7F2] tabular-nums font-sans">
                  {st.num}
                </span>
                <p className="text-xs sm:text-[13px] text-[#6E655F] dark:text-[#A89F96] font-medium leading-snug">
                  {st.label}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export default VibeFarsiMarquee;
