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
  TrendingUp,
  Headphones,
  BookOpen,
  ShoppingBag,
  ShieldAlert,
  Tag,
  Radio,
  Layers,
  ChevronRight,
  ChevronLeft,
  Home,
  LogOut,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { cn } from '@/lib/utils';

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

export type AdminTab = 'stats' | 'courses' | 'categories' | 'books' | 'orders' | 'drm' | 'coupons' | 'media';

interface AdminSidebarProps {
  activeTab: AdminTab;
  setActiveTab: (tab: AdminTab) => void;
  isCollapsed: boolean;
  setIsCollapsed: (collapsed: boolean) => void;
  onLogout: () => void;
}

export function AdminSidebar({
  activeTab,
  setActiveTab,
  isCollapsed,
  setIsCollapsed,
  onLogout,
}: AdminSidebarProps) {
  const { dict, isRtl, localizeHref } = useLanguage();
  const reduce = useReducedMotion() ?? false;
  const uid = useId();

  const navItems: { id: AdminTab; label: string; icon: React.ElementType; badge?: string }[] = [
    { id: 'stats', label: dict.admin_tab_stats, icon: TrendingUp },
    { id: 'courses', label: dict.admin_tab_courses, icon: Headphones },
    { id: 'categories', label: dict.admin_tab_categories, icon: Layers },
    { id: 'books', label: dict.admin_tab_books, icon: BookOpen },
    { id: 'orders', label: dict.admin_tab_orders, icon: ShoppingBag },
    { id: 'drm', label: dict.admin_tab_drm, icon: ShieldAlert },
    { id: 'coupons', label: dict.admin_tab_coupons, icon: Tag },
    { id: 'media', label: dict.admin_tab_media, icon: Radio },
  ];

  return (
    <motion.aside
      initial={false}
      animate={{ width: isCollapsed ? 72 : 260 }}
      transition={reduce ? { duration: 0.15 } : WIDTH_TWEEN}
      className={cn(
        'bg-white dark:bg-[#181614] border-e border-zinc-200 dark:border-zinc-800 flex flex-col justify-between shrink-0 select-none z-30 overflow-hidden'
      )}
    >
      {/* Top Brand & Collapse Bar */}
      <div>
        <div className="h-16 flex items-center justify-between px-3 border-b border-zinc-200 dark:border-zinc-800">
          {!isCollapsed && (
            <div className="ps-2">
              <span className="text-[11px] font-medium text-[#B85D36] dark:text-[#E08A63] block">
                {dict.auth_tag_admin}
              </span>
              <span className="text-xs font-bold text-zinc-900 dark:text-zinc-100 truncate block">
                {dict.admin_brand_name}
              </span>
            </div>
          )}
          <button
            onClick={() => setIsCollapsed(!isCollapsed)}
            className="w-8 h-8 rounded-lg flex items-center justify-center text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition cursor-pointer mx-auto"
            title={isCollapsed ? (dict.admin_menu_expand) : (dict.admin_menu_collapse)}
          >
            {isCollapsed ? <ChevronLeft className="w-4 h-4 rtl:rotate-180" /> : <ChevronRight className="w-4 h-4 rtl:rotate-180" />}
          </button>
        </div>

        {/* Navigation Items (Tarhak Animated Sidebar) */}
        <nav className="p-2 space-y-1">
          <LayoutGroup id={`${uid}-admin-nav`}>
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <motion.button
                  key={item.id}
                  type="button"
                  whileTap={reduce ? undefined : { scale: 0.98 }}
                  onClick={() => setActiveTab(item.id)}
                  className={cn(
                    'relative w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-medium transition-colors duration-200 cursor-pointer',
                    isActive
                      ? 'text-[#B85D36] dark:text-[#E08A63] font-bold'
                      : 'text-[#6E655F] dark:text-zinc-400 hover:bg-[#F7F4EF] dark:hover:bg-zinc-800/70 hover:text-[#1F1A17] dark:hover:text-zinc-100'
                  )}
                  title={isCollapsed ? item.label : undefined}
                >
                  {isActive && (
                    <>
                      <motion.span
                        layoutId="admin-sidebar-active-pill"
                        transition={reduce ? { duration: 0.1 } : SPRING}
                        className="absolute inset-0 rounded-xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 -z-0"
                        aria-hidden="true"
                      />
                      <motion.span
                        layoutId="admin-sidebar-active-bar"
                        transition={reduce ? { duration: 0.1 } : SPRING}
                        className="absolute inset-y-1.5 start-0 w-[3px] rounded-full bg-[#B85D36] dark:bg-[#E08A63] z-10"
                        aria-hidden="true"
                      />
                    </>
                  )}
                  <Icon className={cn('relative z-10 w-4 h-4 shrink-0', isActive ? 'text-[#B85D36] dark:text-[#E08A63]' : 'text-[#6E655F]')} />
                  <AnimatePresence initial={false}>
                    {!isCollapsed && (
                      <motion.span
                        initial={reduce ? false : { opacity: 0, x: isRtl ? 6 : -6 }}
                        animate={{ opacity: 1, x: 0 }}
                        exit={reduce ? { opacity: 0 } : { opacity: 0, x: isRtl ? 6 : -6 }}
                        transition={{ duration: 0.16 }}
                        className="relative z-10 truncate"
                      >
                        {item.label}
                      </motion.span>
                    )}
                  </AnimatePresence>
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
          title={isCollapsed ? (dict.admin_btn_home) : undefined}
        >
          <Home className="w-4 h-4 shrink-0 text-zinc-500" />
          {!isCollapsed && <span>{dict.admin_btn_home}</span>}
        </Link>
        <button
          onClick={onLogout}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs text-[#B85D36] dark:text-[#E08A63] hover:bg-[#B85D36]/10 dark:hover:bg-[#E08A63]/20 transition cursor-pointer"
          title={isCollapsed ? (dict.admin_btn_logout) : undefined}
        >
          <LogOut className="w-4 h-4 shrink-0" />
          {!isCollapsed && <span>{dict.admin_btn_logout}</span>}
        </button>
      </div>
    </motion.aside>
  );
}
