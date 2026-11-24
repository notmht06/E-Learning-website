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
    default: 'bg-stone-900 text-stone-50 dark:bg-[#1E2024] dark:border dark:border-[#6B94E8]/30 dark:text-[#FFFFFF]',
    outline: 'border border-stone-300 dark:border-neutral-700 text-stone-700 dark:text-stone-300',
    secondary: 'bg-stone-100 dark:bg-neutral-800 text-stone-700 dark:text-stone-300',
    accent: 'bg-[#1B3B6F]/10 dark:bg-[#6B94E8]/15 text-[#1B3B6F] dark:text-[#6B94E8] border border-[#1B3B6F]/20 dark:border-[#6B94E8]/20',
    emerald: 'bg-[#1B3B6F]/10 dark:bg-[#6B94E8]/20 text-[#1B3B6F] dark:text-[#6B94E8] border border-[#1B3B6F]/30',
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
