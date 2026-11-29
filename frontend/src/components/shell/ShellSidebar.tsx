'use client';

import React, { useId } from 'react';
import Link from 'next/link';
import {
  AnimatePresence,
  LayoutGroup,
  motion,
  useReducedMotion,
} from 'motion/react';
import {
  ChevronLeft,
  ChevronRight,
  Home,
  LogOut,
  X,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';

const SPRING = {
  type: 'spring' as const,
  stiffness: 420,
  damping: 34,
  mass: 0.75,
};

const WIDTH_TWEEN = {
  type: 'tween' as const,
  duration: 0.28,
  ease: [0.32, 0.72, 0, 1] as [number, number, number, number],
};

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
  const reduce = useReducedMotion() ?? false;
  const uid = useId();

  const homeLabel = dict.ui_main_website;

  const logoutLabel = dict.ui_sign_out;

  const collapseTooltip = isCollapsed
    ? (currentLang === 'en' ? 'Expand Sidebar' : 'گسترش منو')
    : (currentLang === 'en' ? 'Collapse Sidebar' : 'جمع کردن منو');

  const renderSidebarContent = (variant: 'desktop' | 'mobile') => (
    <div className="h-full flex flex-col justify-between">
      {/* Top Header & Collapse Controller */}
      <div>
        <div className="h-16 flex items-center justify-between px-3 border-b border-zinc-200 dark:border-zinc-800">
          {!isCollapsed || variant === 'mobile' ? (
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

        {/* Navigation Items (EduMe Soft Tint + Tarhak Animated Sidebar Rail) */}
        <nav className="p-2.5 space-y-1" role="tablist" aria-label="Portal Navigation">
          <LayoutGroup id={`${uid}-${variant}-nav`}>
            {navItems.filter((item) => !item.hidden).map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              const showLabel = variant === 'mobile' || !isCollapsed;
              return (
                <motion.button
                  key={item.id}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  whileTap={reduce ? undefined : { scale: 0.98 }}
                  onClick={() => {
                    onTabChange(item.id);
                    if (onCloseMobile) onCloseMobile();
                  }}
                  className={`relative w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-[13px] font-medium transition-colors duration-200 cursor-pointer ${
                    isActive
                      ? 'text-[#B85D36] dark:text-[#E08A63] font-bold'
                      : 'text-[#6E655F] dark:text-[#A89F96] hover:bg-[#F7F4EF] dark:hover:bg-[#211E1B] hover:text-[#1F1A17] dark:hover:text-[#FAF7F2]'
                  }`}
                  title={!showLabel ? item.label : undefined}
                >
                  {isActive && (
                    <>
                      <motion.span
                        layoutId={`shell-active-pill-${portalType}-${variant}`}
                        transition={reduce ? { duration: 0.1 } : SPRING}
                        className="absolute inset-0 rounded-xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 -z-0"
                        aria-hidden="true"
                      />
                      <motion.span
                        layoutId={`shell-active-bar-${portalType}-${variant}`}
                        transition={reduce ? { duration: 0.1 } : SPRING}
                        className="absolute inset-y-1.5 start-0 w-[3px] rounded-full bg-[#B85D36] dark:bg-[#E08A63] z-10"
                        aria-hidden="true"
                      />
                    </>
                  )}
                  <div className="relative z-10 flex items-center gap-3 min-w-0">
                    <motion.span
                      animate={reduce ? undefined : { scale: isActive ? 1.05 : 1 }}
                      transition={SPRING}
                      className="flex items-center justify-center shrink-0"
                    >
                      <Icon
                        className={`w-4 h-4 shrink-0 ${
                          isActive ? 'text-[#B85D36] dark:text-[#E08A63]' : 'text-[#6E655F] dark:text-[#A89F96]'
                        }`}
                      />
                    </motion.span>
                    <AnimatePresence initial={false}>
                      {showLabel && (
                        <motion.span
                          initial={reduce ? false : { opacity: 0, x: isRtl ? 6 : -6 }}
                          animate={{ opacity: 1, x: 0 }}
                          exit={reduce ? { opacity: 0 } : { opacity: 0, x: isRtl ? 6 : -6 }}
                          transition={{ duration: 0.16 }}
                          className="truncate"
                        >
                          {item.label}
                        </motion.span>
                      )}
                    </AnimatePresence>
                  </div>

                  {showLabel && item.badge !== undefined && (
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
                </motion.button>
              );
            })}
          </LayoutGroup>
        </nav>
      </div>

      {/* Bottom Footer Actions */}
      <div className="p-2 border-t border-zinc-200 dark:border-zinc-800 space-y-1">
        <Link
          href={localizeHref('/')}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition"
          title={isCollapsed && variant === 'desktop' ? homeLabel : undefined}
        >
          <Home className="w-4 h-4 shrink-0 text-zinc-500" />
          {(variant === 'mobile' || !isCollapsed) && <span className="truncate">{homeLabel}</span>}
        </Link>
        <button
          type="button"
          onClick={onLogout}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs text-[#B85D36] dark:text-[#E08A63] hover:bg-[#B85D36]/10 dark:hover:bg-[#E08A63]/20 transition cursor-pointer"
          title={isCollapsed && variant === 'desktop' ? logoutLabel : undefined}
        >
          <LogOut className="w-4 h-4 shrink-0" />
          {(variant === 'mobile' || !isCollapsed) && <span className="truncate">{logoutLabel}</span>}
        </button>
      </div>
    </div>
  );

  const mobileOffscreenX = isRtl ? '100%' : '-100%';

  return (
    <>
      {/* Desktop Sticky Sidebar (Tarhak Animated Rail Width) */}
      <motion.aside
        initial={false}
        animate={{ width: isCollapsed ? 72 : 260 }}
        transition={reduce ? { duration: 0.15 } : WIDTH_TWEEN}
        className="hidden lg:flex flex-col bg-white dark:bg-[#181614] border-e border-zinc-200 dark:border-zinc-800 shrink-0 select-none z-30 overflow-hidden"
      >
        {renderSidebarContent('desktop')}
      </motion.aside>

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
              initial={reduce ? { opacity: 0 } : { x: mobileOffscreenX }}
              animate={reduce ? { opacity: 1 } : { x: 0 }}
              exit={reduce ? { opacity: 0 } : { x: mobileOffscreenX }}
              transition={{ duration: 0.24, ease: [0.16, 1, 0.3, 1] }}
              className="relative w-72 max-w-[85vw] bg-white dark:bg-[#181614] border-e border-zinc-200 dark:border-zinc-800 h-full shadow-2xl z-10 overflow-y-auto"
            >
              {renderSidebarContent('mobile')}
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
