import React from 'react';
import { cn } from '@/lib/utils';

interface ShadcnBadgeProps {
  children: React.ReactNode;
  variant?: 'default' | 'outline' | 'secondary' | 'accent' | 'emerald';
  className?: string;
}

export function ShadcnBadge({
  children,
  variant = 'default',
  className,
}: ShadcnBadgeProps) {
  const variants = {
    default: 'bg-stone-900 text-stone-50 dark:bg-[#1E2024] dark:border dark:border-[#E08A63]/30 dark:text-[#F7F4EF]',
    outline: 'border border-stone-300 dark:border-neutral-700 text-stone-700 dark:text-stone-300',
    secondary: 'bg-stone-100 dark:bg-neutral-800 text-stone-700 dark:text-stone-300',
    accent: 'bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/20 dark:border-[#E08A63]/20',
    emerald: 'bg-[#B85D36]/10 dark:bg-[#E08A63]/20 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/30',
  };

  return (
    <span
      className={cn(
        'inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-bold transition-colors select-none font-num',
        variants[variant],
        className
      )}
    >
      {children}
    </span>
  );
}
