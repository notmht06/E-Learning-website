'use client';

import React from 'react';
import { motion } from 'motion/react';
import { Layers, Headphones, Award } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { NumberTicker } from '@/components/ui/NumberTicker';

export function VibeFarsiMarquee() {
  const { currentLang } = useLanguage();
  const numberLocale = currentLang === 'en' ? 'en-US' : currentLang === 'ar' ? 'ar-EG' : 'fa-IR';

  const stats = [
    {
      prefix: '+',
      value: 2000,
      suffix: '',
      label: 'فایل دروس و متون',
      icon: <Headphones className="w-4 h-4 shrink-0" />,
      delay: 0,
    },
    {
      prefix: '',
      value: 8,
      suffix: ' رشته تخصصی',
      label: 'منطق، فلسفه، عرفان و اصول',
      icon: <Layers className="w-4 h-4 shrink-0" />,
      delay: 0.1,
    },
    {
      prefix: '+',
      value: 25,
      suffix: ' سال',
      label: 'کرسی تدریس دروس خارج',
      icon: <Award className="w-4 h-4 shrink-0" />,
      delay: 0.2,
    },
  ];

  return (
    <section className="w-full py-2">
      {/* Animated Soft Stat Pills */}
      <div className="max-w-5xl mx-auto px-4 sm:px-6">
        <div className="flex flex-wrap lg:flex-nowrap items-center justify-center gap-3 text-[13px] sm:text-sm text-[#6E655F] dark:text-[#A89F96]">
          {stats.map((st, idx) => (
            <motion.div
              key={idx}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.28, delay: idx * 0.06, ease: [0.22, 1, 0.36, 1] }}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-2xl surface-card"
            >
              <span className="w-7 h-7 rounded-xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center shrink-0">
                {st.icon}
              </span>
              <span className="font-bold text-[#1F1A17] dark:text-[#FAF7F2] tabular-nums inline-flex items-center gap-1">
                {st.prefix}
                <NumberTicker
                  value={st.value}
                  delay={st.delay}
                  locale={numberLocale}
                  className="text-[#1F1A17] dark:text-[#FAF7F2]"
                />
                {st.suffix}
              </span>
              <span className="hidden sm:inline">{st.label}</span>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}

export default VibeFarsiMarquee;
