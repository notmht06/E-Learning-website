'use client';

import React, { useId, useState } from 'react';
import {
  AnimatePresence,
  LayoutGroup,
  motion,
  useReducedMotion,
} from 'motion/react';
import { X } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';

const SPRING = {
  type: 'spring' as const,
  stiffness: 420,
  damping: 34,
  mass: 0.75,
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
  isCollapsed?: boolean;
  onToggleCollapse?: () => void;
  onLogout?: () => void;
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
  isMobileOpen = false,
  onCloseMobile,
}: ShellSidebarProps) {
  const { isRtl, toLocale } = useLanguage();
  const reduce = useReducedMotion() ?? false;
  const uid = useId();
  const [hoveredItemId, setHoveredItemId] = useState<string | null>(null);

  const renderSidebarContent = (variant: 'desktop' | 'mobile') => (
    <div className="h-full flex flex-col">
      {/* Top Header */}
      <div className="h-16 flex items-center justify-between px-3 border-b border-zinc-200 dark:border-zinc-800 shrink-0">
        {variant === 'mobile' ? (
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
            <span
              className="w-3 h-3 rounded-full bg-[#B85D36] dark:bg-[#E08A63] ring-4 ring-[#B85D36]/15 dark:ring-[#E08A63]/15"
              title={portalTitle}
            />
          </div>
        )}

        {/* Mobile close toggle */}
        {variant === 'mobile' && onCloseMobile && (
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

      {/* Navigation Items (Compact Icon-Only Rail on Desktop, Full List on Mobile) */}
      <nav
        className={`flex-1 ${variant === 'desktop' ? 'p-2 space-y-1.5' : 'p-2.5 space-y-1'}`}
        role="tablist"
        aria-label="Portal Navigation"
      >
        <LayoutGroup id={`${uid}-${variant}-nav`}>
          {navItems.filter((item) => !item.hidden).map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            const showLabel = variant === 'mobile';
            const isHovered = variant === 'desktop' && hoveredItemId === item.id;

            return (
              <div
                key={item.id}
                className="relative flex items-center justify-center"
                onMouseEnter={() => variant === 'desktop' && setHoveredItemId(item.id)}
                onMouseLeave={() => variant === 'desktop' && setHoveredItemId(null)}
                onFocus={() => variant === 'desktop' && setHoveredItemId(item.id)}
                onBlur={() => variant === 'desktop' && setHoveredItemId(null)}
              >
                <motion.button
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  aria-label={item.label}
                  whileTap={reduce ? undefined : { scale: 0.94 }}
                  whileHover={reduce ? undefined : { scale: variant === 'desktop' ? 1.04 : 1 }}
                  onClick={() => {
                    onTabChange(item.id);
                    if (onCloseMobile) onCloseMobile();
                  }}
                  className={`relative flex items-center ${
                    variant === 'desktop'
                      ? 'w-11 h-11 justify-center rounded-xl'
                      : 'w-full justify-between px-3.5 py-2.5 rounded-xl text-[13px] font-medium'
                  } transition-colors duration-200 cursor-pointer ${
                    isActive
                      ? 'text-[#B85D36] dark:text-[#E08A63] font-bold'
                      : 'text-[#6E655F] dark:text-[#A89F96] hover:bg-[#F7F4EF] dark:hover:bg-[#211E1B] hover:text-[#1F1A17] dark:hover:text-[#FAF7F2]'
                  }`}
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
                        className="absolute inset-y-2 start-0 w-[3px] rounded-full bg-[#B85D36] dark:bg-[#E08A63] z-10"
                        aria-hidden="true"
                      />
                    </>
                  )}

                  <div className="relative z-10 flex items-center gap-3 min-w-0">
                    <motion.span
                      animate={reduce ? undefined : { scale: isActive ? 1.06 : 1 }}
                      transition={SPRING}
                      className="flex items-center justify-center shrink-0"
                    >
                      <Icon
                        className={`w-[18px] h-[18px] shrink-0 ${
                          isActive ? 'text-[#B85D36] dark:text-[#E08A63]' : 'text-[#6E655F] dark:text-[#A89F96]'
                        }`}
                      />
                    </motion.span>
                    {showLabel && (
                      <span className="truncate">{item.label}</span>
                    )}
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

                {/* Animated Floating RTL Tooltip on Desktop Hover/Focus */}
                <AnimatePresence>
                  {isHovered && (
                    <motion.div
                      role="tooltip"
                      initial={reduce ? { opacity: 0 } : { opacity: 0, x: isRtl ? 6 : -6, scale: 0.95 }}
                      animate={{ opacity: 1, x: 0, scale: 1 }}
                      exit={reduce ? { opacity: 0 } : { opacity: 0, x: isRtl ? 4 : -4, scale: 0.96 }}
                      transition={{ duration: 0.15, ease: [0.22, 1, 0.36, 1] }}
                      className="pointer-events-none absolute start-full ms-3 top-1/2 -translate-y-1/2 z-50 whitespace-nowrap px-3 py-1.5 rounded-xl bg-[#1F1A17] dark:bg-[#FAF7F2] text-[#FAF7F2] dark:text-[#1F1A17] text-xs font-bold shadow-lg border border-white/10 dark:border-black/10 flex items-center gap-2"
                    >
                      <span>{item.label}</span>
                      {item.badge !== undefined && (
                        <span className="px-1.5 py-0.5 rounded-md bg-[#B85D36] text-white text-[10px] font-num tabular-nums">
                          {typeof item.badge === 'number' ? toLocale(item.badge) : item.badge}
                        </span>
                      )}
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            );
          })}
        </LayoutGroup>
      </nav>
    </div>
  );

  const mobileOffscreenX = isRtl ? '100%' : '-100%';

  return (
    <>
      {/* Desktop Sticky Compact Icon-Only Rail */}
      <aside className="hidden lg:flex w-[68px] flex-col bg-white dark:bg-[#181614] border-e border-zinc-200 dark:border-zinc-800 shrink-0 select-none z-30 overflow-visible">
        {renderSidebarContent('desktop')}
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
