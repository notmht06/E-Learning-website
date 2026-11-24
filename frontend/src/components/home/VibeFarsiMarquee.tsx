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
    <section className="w-full py-6 bg-[#F6F7F9] dark:bg-[#111215] border-b border-[#E5E7EB] dark:border-[#22242A]">
      {/* 4 Minimalist Editorial Stats */}
      <div className="max-w-6xl mx-auto px-4 sm:px-6">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-6 text-start">
          {stats.map((st, idx) => (
            <div
              key={idx}
              className="flex items-start gap-3 py-1"
            >
              <div className="w-9 h-9 rounded-xl bg-[#EEF2F9] dark:bg-[#6B94E8]/15 text-[#1B3B6F] dark:text-[#6B94E8] flex items-center justify-center shrink-0 mt-0.5">
                {st.icon}
              </div>
              <div className="space-y-0.5 min-w-0">
                <span className="block text-base sm:text-lg font-extrabold text-[#111827] dark:text-zinc-50 tabular-nums font-sans">
                  {st.num}
                </span>
                <p className="text-xs sm:text-[13px] text-[#4B5563] dark:text-zinc-400 font-medium leading-snug">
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
