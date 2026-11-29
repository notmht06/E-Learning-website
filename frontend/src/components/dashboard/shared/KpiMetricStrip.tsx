'use client';

import React from 'react';
import { useLanguage } from '@/context/LanguageContext';
import { NumberTicker } from '@/components/ui/NumberTicker';

export interface KpiMetricItem {
  id: string;
  serial: string;              // e.g. '[ ۰۱ ]'
  title: string;               // e.g. 'دوره‌های فعال'
  value: string | number;      // e.g. '۲ دوره' or 2
  numericValue?: number;       // Optional numeric value for NumberTicker animation
  unit?: string;               // Optional unit suffix e.g. 'تومان' or 'دوره'
  sublabel?: string;           // e.g. 'شرح اسفار و منطق'
  icon: React.ElementType;     // Lucide icon component
  colorClass?: string;         // Soft circular wrapper classes
  trend?: {
    value: string;
    isPositive: boolean;
  };
}

export interface KpiMetricStripProps {
  metrics: KpiMetricItem[];
  className?: string;
}

export function KpiMetricStrip({ metrics, className = '' }: KpiMetricStripProps) {
  const { currentLang } = useLanguage();
  const numberLocale = currentLang === 'en' ? 'en-US' : currentLang === 'ar' ? 'ar-EG' : 'fa-IR';

  return (
    <div className={`grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-start ${className}`}>
      {metrics.map((item, idx) => {
        const Icon = item.icon;
        const defaultColor = 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]';
        const circleColor = item.colorClass || defaultColor;

        const tickerVal =
          item.numericValue !== undefined
            ? item.numericValue
            : typeof item.value === 'number'
              ? item.value
              : null;

        return (
          <div
            key={item.id}
            className="surface-card-interactive rounded-[20px] p-5 flex items-center justify-between gap-3"
          >
            <div className="space-y-1 min-w-0">
              <span className="text-[13px] font-medium text-[#6E655F] dark:text-[#A89F96] block">
                {item.title}
              </span>
              <span className="text-2xl font-extrabold text-[#1F1A17] dark:text-[#FAF7F2] font-num tabular-nums block">
                {tickerVal !== null ? (
                  <span className="inline-flex items-baseline gap-1.5">
                    <NumberTicker
                      value={tickerVal}
                      delay={idx * 0.08}
                      locale={numberLocale}
                      className="text-[#1F1A17] dark:text-[#FAF7F2]"
                    />
                    {item.unit && (
                      <span className="text-sm font-bold text-[#6E655F] dark:text-[#A89F96]">
                        {item.unit}
                      </span>
                    )}
                  </span>
                ) : (
                  item.value
                )}
              </span>
              {item.sublabel && (
                <span className="text-xs text-[#6E655F] dark:text-[#A89F96] block truncate">
                  {item.sublabel}
                </span>
              )}
              {item.trend && (
                <span
                  className="inline-flex items-center text-xs font-semibold rounded-lg px-2 py-0.5 mt-1 bg-[#FBF0EB] text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63]"
                >
                  {item.trend.value}
                </span>
              )}
            </div>

            {/* Soft-tinted rounded icon halo */}
            <div className={`w-11 h-11 rounded-2xl flex items-center justify-center shrink-0 ${circleColor}`}>
              <Icon className="w-5 h-5" />
            </div>
          </div>
        );
      })}
    </div>
  );
}
