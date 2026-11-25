'use client';

import React from 'react';
import { motion } from 'motion/react';
import { LogIn, UserPlus } from 'lucide-react';
import { AuthTab } from '@/hooks/useAuthForm';

interface AuthTabsProps {
  activeTab: AuthTab;
  onTabChange: (tab: AuthTab) => void;
  loginLabel?: string;
  registerLabel?: string;
}

export function AuthTabs({
  activeTab,
  onTabChange,
  loginLabel = 'ورود به حساب',
  registerLabel = 'ثبت‌نام',
}: AuthTabsProps) {
  return (
    <div className="grid grid-cols-2 p-1 bg-[#EFECE5] dark:bg-[#211E1B] rounded-xl">
      <button
        type="button"
        onClick={() => onTabChange('login')}
        className={`relative py-2 px-3 text-xs sm:text-sm font-bold rounded-lg flex items-center justify-center gap-1.5 transition-colors cursor-pointer ${
          activeTab === 'login'
            ? 'text-[#B85D36] dark:text-[#E08A63]'
            : 'text-[#6E655F] dark:text-[#A89F96] hover:text-[#1F1A17] dark:hover:text-zinc-200'
        }`}
      >
        {activeTab === 'login' && (
          <motion.span
            layoutId="authActiveTabPill"
            transition={{ type: 'spring', stiffness: 420, damping: 34 }}
            className="absolute inset-0 rounded-lg bg-white dark:bg-[#181614] shadow-2xs"
            aria-hidden="true"
          />
        )}
        <span className="relative z-10 inline-flex items-center gap-1.5">
          <LogIn className="w-3.5 h-3.5" />
          <span>{loginLabel}</span>
        </span>
      </button>

      <button
        type="button"
        onClick={() => onTabChange('register')}
        className={`relative py-2 px-3 text-xs sm:text-sm font-bold rounded-lg flex items-center justify-center gap-1.5 transition-colors cursor-pointer ${
          activeTab === 'register'
            ? 'text-[#B85D36] dark:text-[#E08A63]'
            : 'text-[#6E655F] dark:text-[#A89F96] hover:text-[#1F1A17] dark:hover:text-zinc-200'
        }`}
      >
        {activeTab === 'register' && (
          <motion.span
            layoutId="authActiveTabPill"
            transition={{ type: 'spring', stiffness: 420, damping: 34 }}
            className="absolute inset-0 rounded-lg bg-white dark:bg-[#181614] shadow-2xs"
            aria-hidden="true"
          />
        )}
        <span className="relative z-10 inline-flex items-center gap-1.5">
          <UserPlus className="w-3.5 h-3.5" />
          <span>{registerLabel}</span>
        </span>
      </button>
    </div>
  );
}
