'use client';

import React, { useId, useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import { useLanguage } from '@/context/LanguageContext';

export interface BarChartDataPoint {
  id: string;
  label: string;
  value: number;
  formattedValue?: string;
  sublabel?: string;
}

export interface MinimalistBarChartProps {
  title: string;
  subtitle?: string;
  data: BarChartDataPoint[];
  timeRanges?: { id: string; label: string }[];
  activeTimeRange?: string;
  onTimeRangeChange?: (rangeId: string) => void;
  metricUnit?: string;
  className?: string;
}

/**
 * Minimal vertical bar chart (Dribbble shot #2): faint guides, rounded-top bars,
 * and a dark floating tooltip with a caret. Bars are focusable so the tooltip
 * is reachable by keyboard, not only by pointer.
 */
export function MinimalistBarChart({
  title,
  subtitle,
  data,
  timeRanges,
  activeTimeRange,
  onTimeRangeChange,
  metricUnit,
  className = '',
}: MinimalistBarChartProps) {
  const { toLocale } = useLanguage();
  const [activeIndex, setActiveIndex] = useState<number | null>(null);
  const tabId = useId();
  const reduceMotion = useReducedMotion() ?? false;

  const maxValue = Math.max(...data.map((d) => d.value), 1);

  return (
    <div
      className={`space-y-4 rounded-[20px] surface-card p-6 text-start ${className}`}
    >
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-[15px] font-bold text-[#1F1A17] dark:text-[#FAF7F2]">{title}</h2>
          {subtitle && <p className="text-[13px] text-[#6E655F] dark:text-[#A89F96]">{subtitle}</p>}
        </div>

        {timeRanges && timeRanges.length > 0 && (
          <div role="tablist" className="flex items-center gap-1 self-start rounded-xl bg-[#EFECE5]/80 p-1 dark:bg-[#211E1B] sm:self-auto">
            {timeRanges.map((range) => {
              const isActive = activeTimeRange === range.id;
              return (
                <button
                  key={range.id}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => onTimeRangeChange?.(range.id)}
                  className={`relative cursor-pointer rounded-lg px-3 py-1.5 text-[13px] transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#B85D36] ${
                    isActive
                      ? 'font-bold text-[#B85D36] dark:text-[#E08A63]'
                      : 'text-[#6E655F] dark:text-[#A89F96] [@media(hover:hover)]:hover:text-[#1F1A17] dark:[@media(hover:hover)]:hover:text-[#FAF7F2]'
                  }`}
                >
                  {isActive && (
                    <motion.span
                      layoutId={`chart-range-pill-${tabId}`}
                      transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                      className="absolute inset-0 rounded-lg bg-white shadow-2xs dark:bg-[#181614]"
                      aria-hidden="true"
                    />
                  )}
                  <span className="relative z-10">{range.label}</span>
                </button>
              );
            })}
          </div>
        )}
      </div>

      <div className="relative pt-8" onMouseLeave={() => setActiveIndex(null)}>
        {/* Guides */}
        <div className="pointer-events-none absolute inset-x-0 bottom-6 top-8 flex flex-col justify-between">
          <div className="border-b border-dashed border-zinc-200 dark:border-zinc-800" />
          <div className="border-b border-dashed border-zinc-200 dark:border-zinc-800" />
          <div className="border-b border-dashed border-zinc-200 dark:border-zinc-800" />
          <div className="border-b border-zinc-200 dark:border-zinc-800" />
        </div>

        <div className="relative z-10 flex h-48 items-end justify-between gap-2 px-2 sm:gap-4 sm:px-4">
          {data.map((item, index) => {
            const heightPercent = Math.max(Math.round((item.value / maxValue) * 100), 5);
            const isActive = activeIndex === index;
            const valueText = item.formattedValue || `${toLocale(item.value)} ${metricUnit || ''}`.trim();

            return (
              <button
                key={item.id}
                type="button"
                aria-label={`${item.label}: ${valueText}${item.sublabel ? ` (${item.sublabel})` : ''}`}
                className="group relative flex h-full flex-1 cursor-pointer flex-col items-center justify-end focus-visible:outline-none"
                onMouseEnter={() => setActiveIndex(index)}
                onFocus={() => setActiveIndex(index)}
                onBlur={() => setActiveIndex(null)}
              >
                {/* Dark floating tooltip + caret; opacity/transform only */}
                <span
                  role="tooltip"
                  style={{ bottom: `calc(${heightPercent}% * 0.88 + 2rem)` }}
                  className={`pointer-events-none absolute start-1/2 z-30 -translate-x-1/2 whitespace-nowrap rounded-lg bg-[#1F1A17] px-3 py-2 text-center text-white shadow-md transition-[opacity,transform] duration-150 ease-out rtl:translate-x-1/2 dark:bg-zinc-100 dark:text-zinc-900 ${
                    isActive ? 'opacity-100 translate-y-0 scale-100' : 'opacity-0 translate-y-1 scale-95'
                  }`}
                >
                  <span className="block font-num text-xs font-bold">{valueText}</span>
                  {item.sublabel && (
                    <span className="block text-[11px] text-zinc-300 dark:text-zinc-600">{item.sublabel}</span>
                  )}
                  <span
                    aria-hidden="true"
                    className="absolute start-1/2 top-full h-2 w-2 -translate-y-1 -translate-x-1/2 rotate-45 bg-[#1F1A17] rtl:translate-x-1/2 dark:bg-zinc-100"
                  />
                </span>

                <span className="flex h-full w-full items-end justify-center">
                  <motion.span
                    key={`${activeTimeRange}-${item.id}`}
                    style={{ height: `${heightPercent}%` }}
                    initial={reduceMotion ? false : { scaleY: 0, opacity: 0.4 }}
                    animate={{ scaleY: 1, opacity: 1 }}
                    transition={
                      reduceMotion
                        ? { duration: 0 }
                        : { type: 'spring', stiffness: 280, damping: 28, delay: index * 0.03 }
                    }
                    className={`w-full max-w-9 origin-bottom rounded-t-md transition-colors duration-150 ease-out ${
                      isActive ? 'bg-[#9E4B28] dark:bg-[#DB9B4F]' : 'bg-[#B85D36] dark:bg-[#E08A63]'
                    }`}
                  />
                </span>

                <span className="mt-2 block w-full truncate text-center font-num text-xs text-zinc-500 dark:text-zinc-400">
                  {item.label}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
