'use client';

import React from 'react';
import { Layers, Headphones, BookOpen, Award } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';

export function VibeFarsiMarquee() {
  const { dict, toLocale } = useLanguage();

  const stats = [
    {
      num: dict.hero_stat_1_num || `+${toLocale('2,000')}`,
      label: 'فایل دروس و متون',
      icon: <Headphones className="w-4 h-4 shrink-0" />,
    },
    {
      num: dict.hero_stat_2_num || `${toLocale(8)} رشته تخصصی`,
      label: 'منطق، فلسفه، عرفان و اصول',
      icon: <Layers className="w-4 h-4 shrink-0" />,
    },
    {
      num: dict.hero_stat_4_num || `+${toLocale(25)} سال`,
      label: 'کرسی تدریس دروس خارج',
      icon: <Award className="w-4 h-4 shrink-0" />,
    },
  ];

  return (
    <section className="w-full py-1">
      {/* Quiet Single-Line Editorial Stat Strip */}
      <div className="max-w-4xl mx-auto px-4 sm:px-6">
        <div className="flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-[13px] sm:text-sm text-[#6E655F] dark:text-[#A89F96]">
          {stats.map((st, idx) => (
            <div key={idx} className="inline-flex items-center gap-2">
              <span className="text-[#B85D36] dark:text-[#E08A63]">{st.icon}</span>
              <span className="font-bold text-[#1F1A17] dark:text-[#FAF7F2] tabular-nums">{st.num}</span>
              <span>{st.label}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export default VibeFarsiMarquee;
