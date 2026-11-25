'use client';

import React from 'react';
import { motion, MotionConfig } from 'motion/react';
import { cn } from '@/lib/utils';

export interface DiscreteTabItem {
  id: string;
  label: string;
  icon: React.ElementType;
}

interface DiscreteTabsProps {
  items: DiscreteTabItem[];
  value: string;
  onChange: (id: string) => void;
  ariaLabel?: string;
  className?: string;
}

const ROW_EASE: [number, number, number, number] = [0.215, 0.61, 0.355, 1];

/**
 * Adapted from Tarhak (tarhak.ir) Discrete Tabs:
 * Compact icon tabs with spring-driven label expansion on active selection.
 */
export function DiscreteTabs({
  items,
  value,
  onChange,
  ariaLabel = 'فیلتر',
  className,
}: DiscreteTabsProps) {
  return (
    <div
      dir="rtl"
      role="tablist"
      aria-label={ariaLabel}
      className={cn('flex items-center gap-2', className)}
    >
      <MotionConfig transition={{ type: 'spring', duration: 0.65, bounce: 0.25 }}>
        {items.map((tab) => {
          const isActive = value === tab.id;
          const Icon = tab.icon;

          return (
            <motion.button
              key={tab.id}
              type="button"
              role="tab"
              layout
              aria-selected={isActive}
              aria-label={tab.label}
              onClick={() => onChange(tab.id)}
              transition={{
                layout: {
                  type: 'spring',
                  bounce: 0.2,
                  duration: 0.5,
                  ease: ROW_EASE,
                },
              }}
              className={cn(
                'flex h-10 cursor-pointer items-center gap-x-2 overflow-hidden px-3.5 outline-none transition-colors duration-200',
                'focus-visible:ring-2 focus-visible:ring-[#B85D36]/40',
                isActive
                  ? 'bg-white dark:bg-[#181614] text-[#B85D36] dark:text-[#E08A63] font-bold shadow-xs'
                  : 'bg-[#EFECE5]/80 dark:bg-[#211E1B] text-[#6E655F] dark:text-[#A89F96] hover:bg-[#FBF0EB] hover:text-[#B85D36] dark:hover:text-[#E08A63]'
              )}
              style={{ borderRadius: isActive ? 14 : 20 }}
            >
              <motion.span layout className="shrink-0">
                <Icon className="w-4 h-4" />
              </motion.span>

              {isActive && (
                <motion.span
                  initial={{ opacity: 0, x: 8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{
                    type: 'spring',
                    bounce: 0.1,
                    duration: 0.25,
                    ease: ROW_EASE,
                  }}
                  className="whitespace-nowrap text-[13px]"
                >
                  {tab.label}
                </motion.span>
              )}
            </motion.button>
          );
        })}
      </MotionConfig>
    </div>
  );
}

export default DiscreteTabs;
