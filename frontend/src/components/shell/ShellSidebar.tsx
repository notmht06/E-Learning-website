'use client';

import React from 'react';
import Link from 'next/link';
import { motion, AnimatePresence } from 'motion/react';
import {
  ChevronLeft,
  ChevronRight,
  Home,
  LogOut,
  X,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';

export interface ShellNavItem {
  id: string;
  label: string;
  icon: React.ElementType;
  badge?: string | number;
  hidden?: boolean;
}

export interface ShellSidebarProps {
  portalType: 'student' | 'admin';
  portalBadge: string;
  portalTitle: string;
  navItems: ShellNavItem[];
  activeTab: string;
  onTabChange: (tabId: string) => void;
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  onLogout: () => void;
  isMobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export function ShellSidebar({
  portalType,
  portalBadge,
  portalTitle,
  navItems,
  activeTab,
  onTabChange,
  isCollapsed,
  onToggleCollapse,
  onLogout,
  isMobileOpen = false,
  onCloseMobile,
}: ShellSidebarProps) {
  const { dict, currentLang, isRtl, toLocale, localizeHref } = useLanguage();

  const homeLabel = dict.ui_main_website;

  const logoutLabel = dict.ui_sign_out;

  const collapseTooltip = isCollapsed
    ? (currentLang === 'en' ? 'Expand Sidebar' : 'گسترش منو')
    : (currentLang === 'en' ? 'Collapse Sidebar' : 'جمع کردن منو');

  const sidebarContent = (
    <div className="h-full flex flex-col justify-between">
      {/* Top Header & Collapse Controller */}
      <div>
        <div className="h-16 flex items-center justify-between px-3 border-b border-zinc-200 dark:border-zinc-800">
          {!isCollapsed ? (
            <div className="ps-2 min-w-0">
              <span className="text-[11px] font-mono text-[#B85D36] dark:text-[#E08A63] block">
                {portalBadge}
              </span>
              <span className="text-xs font-bold text-zinc-900 dark:text-zinc-100 truncate block">
                {portalTitle}
              </span>
            </div>
          ) : (
            <div className="w-full flex justify-center">
              <span className="w-2.5 h-2.5 rounded-full bg-[#B85D36] dark:bg-[#E08A63]" />
            </div>
          )}

          {/* Desktop collapse toggle */}
          <button
            type="button"
            onClick={onToggleCollapse}
            className="hidden lg:flex w-8 h-8 rounded-lg items-center justify-center text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-all duration-200 ease-out active:scale-90 cursor-pointer shrink-0"
            title={collapseTooltip}
            aria-label={collapseTooltip}
          >
            {isCollapsed ? (
              <ChevronLeft className={`w-4 h-4 ${isRtl ? 'rotate-180' : ''}`} />
            ) : (
              <ChevronRight className={`w-4 h-4 ${isRtl ? 'rotate-180' : ''}`} />
            )}
          </button>

          {/* Mobile close toggle */}
          {onCloseMobile && (
            <button
              type="button"
              onClick={onCloseMobile}
              className="lg:hidden w-8 h-8 rounded-lg flex items-center justify-center text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-all duration-200 ease-out active:scale-90 cursor-pointer"
              aria-label="Close Mobile Menu"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Navigation Items (EduMe Soft Tint + Tarhak Spring Sliding Pill) */}
        <nav className="p-2.5 space-y-1" role="tablist" aria-label="Portal Navigation">
          {navItems.filter((item) => !item.hidden).map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => {
                  onTabChange(item.id);
                  if (onCloseMobile) onCloseMobile();
                }}
                className={`relative w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-[13px] font-medium transition-colors duration-200 active:scale-[0.98] cursor-pointer ${
                  isActive
                    ? 'text-[#B85D36] dark:text-[#E08A63] font-bold'
                    : 'text-[#6E655F] dark:text-[#A89F96] hover:bg-[#F7F4EF] dark:hover:bg-[#211E1B] hover:text-[#1F1A17] dark:hover:text-[#FAF7F2]'
                }`}
                title={isCollapsed ? item.label : undefined}
              >
                {isActive && (
                  <motion.span
                    layoutId={`shell-active-pill-${portalType}`}
                    transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                    className="absolute inset-0 rounded-xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 -z-0"
                    aria-hidden="true"
                  />
                )}
                <div className="relative z-10 flex items-center gap-3 min-w-0">
                  <Icon
                    className={`w-4 h-4 shrink-0 ${
                      isActive ? 'text-[#B85D36] dark:text-[#E08A63]' : 'text-[#6E655F] dark:text-[#A89F96]'
                    }`}
                  />
                  {!isCollapsed && <span className="truncate">{item.label}</span>}
                </div>

                {!isCollapsed && item.badge !== undefined && (
                  <span
                    className={`relative z-10 px-2 py-0.5 text-xs rounded-lg font-num tabular-nums shrink-0 ${
                      isActive
                        ? 'bg-white/80 dark:bg-[#181614] text-[#B85D36] dark:text-[#E08A63] font-bold'
                        : 'bg-[#EFECE5] dark:bg-[#211E1B] text-[#6E655F] dark:text-[#A89F96]'
                    }`}
                  >
                    {typeof item.badge === 'number' ? toLocale(item.badge) : item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Bottom Footer Actions */}
      <div className="p-2 border-t border-zinc-200 dark:border-zinc-800 space-y-1">
        <Link
          href={localizeHref('/')}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition"
          title={isCollapsed ? homeLabel : undefined}
        >
          <Home className="w-4 h-4 shrink-0 text-zinc-500" />
          {!isCollapsed && <span className="truncate">{homeLabel}</span>}
        </Link>
        <button
          type="button"
          onClick={onLogout}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs text-[#B85D36] dark:text-[#E08A63] hover:bg-[#B85D36]/10 dark:hover:bg-[#E08A63]/20 transition cursor-pointer"
          title={isCollapsed ? logoutLabel : undefined}
        >
          <LogOut className="w-4 h-4 shrink-0" />
          {!isCollapsed && <span className="truncate">{logoutLabel}</span>}
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Sticky Sidebar */}
      <aside
        className={`hidden lg:flex flex-col bg-white dark:bg-[#181614] border-e border-zinc-200 dark:border-zinc-800 transition duration-200 shrink-0 select-none z-30 ${
          isCollapsed ? 'w-16' : 'w-64'
        }`}
      >
        {sidebarContent}
      </aside>

      {/* Mobile Drawer Overlay */}
      <AnimatePresence>
        {isMobileOpen && (
          <div className="lg:hidden fixed inset-0 z-50 flex">
            {/* Backdrop */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="fixed inset-0 bg-black/50 backdrop-blur-xs"
              onClick={onCloseMobile}
              aria-hidden="true"
            />

            {/* Drawer Body */}
            <motion.div
              initial={{ x: '-100%' }}
              animate={{ x: 0 }}
              exit={{ x: '-100%' }}
              transition={{ duration: 0.24, ease: [0.16, 1, 0.3, 1] }}
              className="relative w-72 max-w-[85vw] bg-white dark:bg-[#181614] border-e border-zinc-200 dark:border-zinc-800 h-full shadow-2xl z-10 overflow-y-auto"
            >
              {sidebarContent}
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
