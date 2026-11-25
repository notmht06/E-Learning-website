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
    <section className="w-full py-6 bg-white/60 dark:bg-[#111215]/60 border-y border-[#E6E1D8] dark:border-[#27282D]">
      {/* 4 Counter Stats with Persian Numerals */}
      <div className="max-w-6xl mx-auto px-4 sm:px-6">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-start">
          {stats.map((st, idx) => (
            <div
              key={idx}
              className="p-4 sm:p-5 rounded-2xl border border-[#E6E1D8] dark:border-[#27282D] bg-[#FAF8F5] dark:bg-[#141518] space-y-2 shadow-2xs"
            >
              <div className="flex items-center gap-2 text-[#8A532B] dark:text-[#C58B43]">
                {st.icon}
                <span className="text-lg sm:text-xl font-extrabold tabular-nums font-sans">
                  {st.num}
                </span>
              </div>
              <p className="text-[13px] sm:text-sm text-zinc-600 dark:text-zinc-300 font-medium leading-relaxed">
                {st.label}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export default VibeFarsiMarquee;
