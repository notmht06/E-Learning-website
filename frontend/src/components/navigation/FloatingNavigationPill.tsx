'use client';

import React, { useState, useEffect, useRef } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { motion, AnimatePresence, useReducedMotion } from 'motion/react';
import {
  BookOpen,
  Search,
  Moon,
  Sun,
  ShoppingBag,
  GraduationCap,
  LogIn,
  Menu,
  X,
  Globe,
  Compass,
  Headphones,
  Scroll,
  ShieldAlert,
  ChevronDown,
  Bell,
  CalendarClock,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { useLanguage } from '@/context/LanguageContext';
import { useTheme } from '@/context/ThemeContext';
import { useCart } from '@/context/CartContext';
import { useData } from '@/context/DataContext';
import { apiClient } from '@/services/apiClient';
import { SCHOLAR_NAME, PLATFORM_NAME, getScholarName } from '@/lib/constants';
import { SupportedLang } from '@/locales';
import { NavbarCoursesMegaMenu } from './NavbarCoursesMegaMenu';

import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from '@/components/ui';

interface FloatingNavigationPillProps {
  onOpenCart?: () => void;
  cartCount?: number;
}

export const FloatingNavigationPill: React.FC<FloatingNavigationPillProps> = ({
  onOpenCart,
  cartCount: propCartCount,
}) => {
  const pathname = usePathname();
  const { isAuthenticated, isAdmin, user, isLoading: isAuthLoading } = useAuth();
  const { currentLang, setLanguage, dict, isRtl, toLocale, localizeHref } = useLanguage();
  const { theme, toggleTheme } = useTheme();
  const { items: cartItems, openCart } = useCart();
  const { categories, courses, siteConfig } = useData();
  const reduceMotion = useReducedMotion() ?? false;

  const [isMobileOpen, setIsMobileOpen] = useState(false);
  const [isMounted, setIsMounted] = useState(false);
  const [isMegaMenuOpen, setIsMegaMenuOpen] = useState(false);
  const [activeMegaTab, setActiveMegaTab] = useState<'offline' | 'online'>('offline');
  const [hasUnreadNotif, setHasUnreadNotif] = useState(false);
  const [notifTab, setNotifTab] = useState<'upcoming' | 'updates'>('upcoming');

  useEffect(() => {
    setIsMounted(true);
  }, []);
  const [liveNotifications, setLiveNotifications] = useState<
    Array<{
      id: string;
      course_id?: string | null;
      title: string;
      message: string;
      scheduled_for?: string | null;
      is_read: boolean;
    }>
  >([]);

  useEffect(() => {
    if (!isAuthenticated) {
      setLiveNotifications([]);
      return;
    }
    let mounted = true;
    apiClient.notifications
      .getMy()
      .then((res) => {
        if (!mounted) return;
        setLiveNotifications(res.notifications || []);
        setHasUnreadNotif((res.unread_count ?? 0) > 0);
      })
      .catch(() => {
        // Keep graceful default bell items when offline/unauthenticated
      });
    return () => {
      mounted = false;
    };
  }, [isAuthenticated]);

  const headerRef = useRef<HTMLElement | null>(null);
  const megaTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (headerRef.current && !headerRef.current.contains(e.target as Node)) {
        setIsMobileOpen(false);
        setIsMegaMenuOpen(false);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsMobileOpen(false);
        setIsMegaMenuOpen(false);
      }
    };

    document.addEventListener('mousedown', handleOutsideClick);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
      document.removeEventListener('keydown', handleKeyDown);
      if (megaTimeoutRef.current) clearTimeout(megaTimeoutRef.current);
    };
  }, []);

  const totalCartCount = propCartCount !== undefined ? propCartCount : cartItems.length;

  const handleOpenSearch = () => {
    if (typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent('open-command-palette'));
    }
  };

  const handleCartClick = () => {
    if (onOpenCart) {
      onOpenCart();
    } else {
      openCart();
    }
  };

  const handleMouseEnterCourses = () => {
    if (megaTimeoutRef.current) clearTimeout(megaTimeoutRef.current);
    setIsMegaMenuOpen(true);
  };

  const handleMouseLeaveCourses = () => {
    megaTimeoutRef.current = setTimeout(() => {
      setIsMegaMenuOpen(false);
    }, 400);
  };

  const languages: { code: SupportedLang; label: string; flag: string }[] = [
    { code: 'fa', label: 'فارسی', flag: '🇮🇷' },
    { code: 'ar', label: 'العربية', flag: '🇸🇦' },
    { code: 'en', label: 'English', flag: '🇬🇧' },
  ];

  const isActivePath = (target: string) => {
    const localized = localizeHref(target);
    if (target === '/') {
      return pathname === '/' || pathname === localized;
    }
    return pathname === localized || pathname?.startsWith(`${localized}/`);
  };

  return (
    <header
      ref={headerRef}
      className="sticky top-3 sm:top-5 z-40 mx-auto w-[calc(100%-1.5rem)] sm:w-[calc(100%-2.5rem)] max-w-7xl transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-300"
    >
      <div className="rounded-full bg-[#F7F4EF]/90 dark:bg-[#121316]/90 backdrop-blur-xl border border-[#E6DFD5] dark:border-[#22242A] shadow-lg shadow-black/5 px-3 sm:px-4 xl:px-5 py-2 flex items-center justify-between gap-2 xl:gap-3 2xl:gap-5 flex-nowrap shrink-0 overflow-visible">
        {/* Brand Identity / Scholar */}
        <Link
          href={localizeHref('/')}
          className="flex items-center gap-2 sm:gap-2.5 group min-w-0 shrink sm:shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36] rounded-full pe-1"
          title={dict.nav_home}
        >
          <div className="w-8 h-8 sm:w-9 sm:h-9 rounded-full bg-[#B85D36] text-white flex items-center justify-center shadow-xs transition-transform duration-200 shrink-0">
            <BookOpen className="w-4 h-4 text-[#F7F4EF] shrink-0" />
          </div>
          <div className="flex flex-col text-start leading-tight min-w-0">
            <span className="text-xs xl:text-sm font-bold text-[#1F1A17] dark:text-[#F7F4EF] truncate">
              {dict.scholar_name || SCHOLAR_NAME}
            </span>
          </div>
        </Link>

        {/* Center Desktop Navigation Links (4 Focused Links, Uncluttered) */}
        <nav
          aria-label="ناوبری اصلی"
          className="hidden lg:flex items-center gap-1 xl:gap-2 text-[13px] xl:text-sm font-medium text-zinc-700 dark:text-zinc-300 flex-nowrap shrink-0 whitespace-nowrap"
        >
          {/* 1. Lectures & Seminars */}
          <Link
            href={localizeHref('/lectures')}
            aria-current={isActivePath('/lectures') ? 'page' : undefined}
            className={`inline-flex items-center justify-center h-8 px-2.5 xl:px-3.5 rounded-full transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50 ${
              isActivePath('/lectures')
                ? 'bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] font-bold'
                : 'hover:bg-black/5 dark:hover:bg-white/5 hover:text-[#B85D36] dark:hover:text-[#E08A63]'
            }`}
          >
            {dict.nav_lectures_sessions || 'دروس و نشست‌ها'}
          </Link>

          {/* 2. Courses with Mega-Menu Trigger */}
          <div
            className="relative shrink-0 flex items-center h-8 whitespace-nowrap"
            onMouseEnter={handleMouseEnterCourses}
            onMouseLeave={handleMouseLeaveCourses}
          >
            <Link
              href={localizeHref('/courses')}
              aria-current={isActivePath('/courses') ? 'page' : undefined}
              aria-expanded={isMegaMenuOpen}
              aria-haspopup="true"
              className={`inline-flex items-center justify-center h-8 px-2.5 xl:px-3.5 rounded-full transition-colors gap-1 cursor-pointer whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50 ${
                isMegaMenuOpen || isActivePath('/courses')
                  ? 'bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] font-bold'
                  : 'hover:bg-black/5 dark:hover:bg-white/5 hover:text-[#B85D36] dark:hover:text-[#E08A63]'
              }`}
            >
              <span className="whitespace-nowrap">{dict.nav_courses}</span>
              <ChevronDown
                className={`w-3.5 h-3.5 transition-transform duration-200 shrink-0 ${
                  isMegaMenuOpen ? 'rotate-180 text-[#B85D36] dark:text-[#E08A63]' : ''
                }`}
              />
            </Link>
          </div>

          {/* 3. Curriculum Roadmap */}
          <Link
            href={localizeHref('/roadmap')}
            aria-current={isActivePath('/roadmap') ? 'page' : undefined}
            className={`inline-flex items-center justify-center h-8 px-2.5 xl:px-3.5 rounded-full transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50 ${
              isActivePath('/roadmap')
                ? 'bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] font-bold'
                : 'hover:bg-black/5 dark:hover:bg-white/5 hover:text-[#B85D36] dark:hover:text-[#E08A63]'
            }`}
          >
            <span className="whitespace-nowrap">{dict.nav_roadmap}</span>
          </Link>

          {/* 5. Scholarly Articles */}
          <Link
            href={localizeHref('/articles')}
            aria-current={isActivePath('/articles') ? 'page' : undefined}
            className={`inline-flex items-center justify-center h-8 px-2 xl:px-3 rounded-full transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50 ${
              isActivePath('/articles')
                ? 'bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] font-bold'
                : 'hover:bg-black/5 dark:hover:bg-white/5 hover:text-[#B85D36] dark:hover:text-[#E08A63]'
            }`}
          >
            <span className="whitespace-nowrap">{dict.nav_articles}</span>
          </Link>
        </nav>

        {/* Right Action Icons & Controls */}
        <div className="flex items-center gap-1 sm:gap-2 flex-nowrap shrink-0">
          {/* Search Trigger */}
          <button
            type="button"
            onClick={handleOpenSearch}
            className="p-2 rounded-full text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-black/5 dark:hover:bg-white/5 transition-all duration-200 ease-out active:scale-90 flex items-center justify-center cursor-pointer shrink-0"
            aria-label={dict.nav_search_aria}
            title={dict.nav_search_aria}
          >
            <Search className="w-4 h-4 shrink-0" />
          </button>

          {/* Theme Toggle */}
          <button
            type="button"
            onClick={toggleTheme}
            className="p-2 rounded-full text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-black/5 dark:hover:bg-white/5 transition-all duration-200 ease-out active:scale-90 cursor-pointer shrink-0"
            aria-label={dict.pill_nav_theme_aria}
            title={dict.pill_nav_theme_aria}
          >
            {theme === 'dark' ? (
              <Sun className="w-4 h-4 text-[#E08A63] shrink-0" />
            ) : (
              <Moon className="w-4 h-4 text-[#B85D36] shrink-0" />
            )}
          </button>

          {/* Multi-language switcher temporarily hidden for launch - Persian default */}

          {/* Notifications Bell Dropdown (client-mounted to avoid Radix useId SSR mismatch) */}
          {!isMounted ? (
            <button
              type="button"
              className="group relative p-2 rounded-full text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-black/5 dark:hover:bg-white/5 transition-all duration-150 ease-out active:scale-90 cursor-pointer shrink-0"
              aria-label="اعلانات و کلاس‌های پیش‌رو"
              title="اعلانات و کلاس‌های پیش‌رو"
            >
              <Bell className="w-4 h-4 shrink-0" />
            </button>
          ) : (
          <DropdownMenu modal={false} dir={isRtl ? 'rtl' : 'ltr'} onOpenChange={(open) => { if (open) setHasUnreadNotif(false); }}>
            <DropdownMenuTrigger asChild>
              <button
                type="button"
                className="group relative p-2 rounded-full text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-black/5 dark:hover:bg-white/5 transition-all duration-150 ease-out active:scale-90 cursor-pointer shrink-0"
                aria-label="اعلانات و کلاس‌های پیش‌رو"
                title="اعلانات و کلاس‌های پیش‌رو"
              >
                <Bell className="w-4 h-4 shrink-0 transition-transform duration-200 ease-out group-hover:rotate-12" />
                {hasUnreadNotif && (
                  <span className="absolute top-1.5 end-1.5 w-2 h-2 rounded-full bg-[#B85D36] ring-2 ring-[#F7F4EF] dark:ring-[#121316]" />
                )}
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent
              align="end"
              sideOffset={10}
              className="w-80 sm:w-96 p-2 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] shadow-xl text-[#1F1A17] dark:text-[#FAF7F2] overflow-hidden"
            >
              <div dir={isRtl ? 'rtl' : 'ltr'}>
                <div className="px-2.5 py-2 border-b border-[#E6DFD5]/70 dark:border-[#2A2622] flex items-center justify-between gap-2">
                  <span className="text-xs sm:text-[13px] font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                    اعلانات و کلاس‌ها
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setHasUnreadNotif(false);
                      liveNotifications.forEach((n) => {
                        if (!n.is_read) {
                          apiClient.notifications.markRead(n.id).catch((err) => {
                            console.warn('Failed to mark notification read:', err);
                          });
                        }
                      });
                      setLiveNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
                    }}
                    className="text-xs font-bold text-[#B85D36] dark:text-[#E08A63] rounded-lg border border-transparent px-2 py-1 transition-colors duration-200 hover:border-[#B85D36]/40 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/40 dark:hover:bg-[#E08A63]/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35 cursor-pointer shrink-0"
                  >
                    خواندن همه
                  </button>
                </div>

                {/* 2-Tab Switcher: Upcoming Classes vs General Updates */}
                <div className="grid grid-cols-2 gap-1 p-1 mt-1.5 rounded-xl bg-[#EFECE5] dark:bg-[#211E1B]">
                  {(
                    [
                      { id: 'upcoming', label: 'کلاس‌های پیش‌رو' },
                      { id: 'updates', label: 'اطلاعیه‌ها' },
                    ] as const
                  ).map((tab) => {
                    const active = notifTab === tab.id;
                    return (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => setNotifTab(tab.id)}
                        className={`relative py-1.5 px-2 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                          active
                            ? 'text-[#B85D36] dark:text-[#E08A63]'
                            : 'text-[#6E655F] dark:text-[#A89F96] hover:text-[#1F1A17] dark:hover:text-white'
                        }`}
                      >
                        {active && (
                          <motion.span
                            layoutId="notif-bell-tab"
                            transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                            className="pointer-events-none absolute inset-0 rounded-lg bg-white dark:bg-[#181614] shadow-2xs"
                          />
                        )}
                        <span className="relative z-10">{tab.label}</span>
                      </button>
                    );
                  })}
                </div>

                <div className="py-1.5 max-h-80 overflow-y-auto overflow-x-hidden">
                  <AnimatePresence mode="wait" initial={false}>
                    <motion.div
                      key={notifTab}
                      initial={reduceMotion ? false : { opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={reduceMotion ? undefined : { opacity: 0, y: -4 }}
                      transition={{ duration: 0.18, ease: [0.16, 1, 0.3, 1] }}
                      className="space-y-1"
                    >
                      {(() => {
                        const upcomingItems = liveNotifications.filter(
                          (n) => n.id.startsWith('live-') || Boolean(n.scheduled_for)
                        );
                        const updateItems = liveNotifications.filter(
                          (n) => !n.id.startsWith('live-') && !n.scheduled_for
                        );
                        const activeItems = notifTab === 'upcoming' ? upcomingItems : updateItems;

                        if (activeItems.length > 0) {
                          return activeItems.slice(0, 5).map((notif) => (
                            <DropdownMenuItem
                              key={notif.id}
                              asChild
                              onSelect={() => {
                                if (!notif.is_read) {
                                  apiClient.notifications.markRead(notif.id).catch((err) => {
                                    console.warn('Failed to mark notification read:', err);
                                  });
                                  setLiveNotifications((prev) =>
                                    prev.map((n) => (n.id === notif.id ? { ...n, is_read: true } : n))
                                  );
                                }
                              }}
                              className="rounded-xl p-2.5 flex items-start gap-2.5 hover:bg-[#FBF0EB] focus:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 dark:focus:bg-[#E08A63]/15 cursor-pointer"
                            >
                              <Link
                                href={localizeHref(notif.course_id ? `/courses/${notif.course_id}` : '/dashboard')}
                                className="flex items-start gap-2.5 w-full min-w-0"
                              >
                                <span className="w-8 h-8 rounded-lg bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center shrink-0 mt-0.5">
                                  {notifTab === 'upcoming' ? (
                                    <CalendarClock className="w-4 h-4" />
                                  ) : (
                                    <Bell className="w-4 h-4" />
                                  )}
                                </span>
                                <div className="space-y-1 text-start flex-1 min-w-0">
                                  <div className="flex items-center justify-between gap-2">
                                    <p className="text-xs font-bold text-[#1F1A17] dark:text-[#FAF7F2] whitespace-normal break-words leading-snug">
                                      {notif.title}
                                    </p>
                                    {!notif.is_read && (
                                      <span className="w-2 h-2 rounded-full bg-[#B85D36] shrink-0" />
                                    )}
                                  </div>
                                  <p className="text-xs text-[#6E655F] dark:text-[#A89F96] leading-relaxed whitespace-normal break-words">
                                    {notif.message}
                                  </p>
                                </div>
                              </Link>
                            </DropdownMenuItem>
                          ));
                        }

                        if (notifTab === 'upcoming') {
                          return (
                            <div className="rounded-xl p-3 text-center text-xs text-[#6E655F] dark:text-[#A89F96]">
                              در حال حاضر کلاس آنلاین پیش‌رویی ثبت نشده است.
                            </div>
                          );
                        }

                        if (!siteConfig?.announcement_bar_text) {
                          return (
                            <div className="rounded-xl p-3 text-center text-xs text-[#6E655F] dark:text-[#A89F96]">
                              اطلاعیه جدیدی وجود ندارد.
                            </div>
                          );
                        }

                        return (
                          <DropdownMenuItem
                            asChild
                            className="rounded-xl p-2.5 flex items-start gap-2.5 hover:bg-[#FBF0EB] focus:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 dark:focus:bg-[#E08A63]/15 cursor-pointer"
                          >
                            <Link href={localizeHref('/courses')} className="flex items-start gap-2.5 w-full min-w-0">
                              <span className="w-8 h-8 rounded-lg bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center shrink-0 mt-0.5">
                                <Bell className="w-4 h-4" />
                              </span>
                              <div className="space-y-1 text-start flex-1 min-w-0">
                                <p className="text-xs font-bold text-[#1F1A17] dark:text-[#FAF7F2] whitespace-normal break-words leading-snug">
                                  اطلاعیه رسمی
                                </p>
                                <p className="text-xs text-[#6E655F] dark:text-[#A89F96] leading-relaxed whitespace-normal break-words">
                                  {siteConfig.announcement_bar_text}
                                </p>
                              </div>
                            </Link>
                          </DropdownMenuItem>
                        );
                      })()}
                    </motion.div>
                  </AnimatePresence>
                </div>
              </div>
            </DropdownMenuContent>
          </DropdownMenu>
          )}

          {/* Cart Drawer Trigger */}
          <button
            type="button"
            onClick={handleCartClick}
            className="relative p-2 rounded-full text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-black/5 dark:hover:bg-white/5 transition-all duration-200 ease-out active:scale-90 cursor-pointer shrink-0"
            aria-label={dict.nav_bag}
            title={dict.nav_bag}
          >
            <ShoppingBag className="w-4 h-4 shrink-0" />
            {totalCartCount > 0 && (
              <span className="absolute top-0.5 end-0.5 min-w-[16px] h-4 px-1 rounded-full bg-[#B85D36] text-white text-[11px] font-bold flex items-center justify-center leading-none font-num animate-in zoom-in-75 duration-150">
                {toLocale(totalCartCount)}
              </span>
            )}
          </button>

          {/* Student Auth Portal Link with Skeleton Pulse */}
          {isAuthLoading ? (
            <div className="hidden sm:block w-24 h-8 rounded-full bg-black/5 dark:bg-white/5 animate-pulse shrink-0" />
          ) : isAuthenticated ? (
            <div className="hidden sm:flex items-center gap-1.5 shrink-0">
              {isAdmin && (
                <Link
                  href={localizeHref('/admin')}
                  className="flex items-center gap-1.5 px-2.5 xl:px-3 py-1.5 rounded-full bg-[#B85D36]/10 hover:bg-[#B85D36]/15 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/20 text-xs font-bold transition-all duration-200 ease-out active:scale-95 whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
                  title={dict.nav_admin}
                >
                  <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
                  <span className="whitespace-nowrap">{dict.nav_admin}</span>
                </Link>
              )}
              <Link
                href={localizeHref('/dashboard')}
                className="flex items-center gap-1.5 px-2.5 xl:px-3 py-1.5 rounded-full bg-[#B85D36]/10 hover:bg-[#B85D36]/15 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/20 text-xs font-bold transition-all duration-200 ease-out active:scale-95 whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
                title={dict.nav_dashboard}
              >
                <GraduationCap className="w-3.5 h-3.5 shrink-0" />
                <span className="whitespace-nowrap">{dict.nav_dashboard}</span>
              </Link>
            </div>
          ) : (
            <Link
              href={localizeHref('/login')}
              className="hidden sm:flex items-center gap-1.5 px-2.5 xl:px-3.5 py-1.5 rounded-full bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold shadow-xs transition-all duration-200 ease-out active:scale-95 whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
              title={dict.pill_nav_portal || dict.nav_login}
            >
              <LogIn className="w-3.5 h-3.5 shrink-0" />
              <span className="whitespace-nowrap">{dict.pill_nav_portal || dict.nav_login}</span>
            </Link>
          )}

          {/* Mobile Menu Toggle */}
          <button
            type="button"
            onClick={() => setIsMobileOpen(!isMobileOpen)}
            className="lg:hidden p-2 rounded-full text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-black/5 dark:hover:bg-white/5 transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 cursor-pointer shrink-0 active:scale-90"
            aria-label={dict.pill_nav_menu_toggle}
            aria-expanded={isMobileOpen}
            aria-controls="mobile-nav-drawer"
          >
            <AnimatePresence mode="wait" initial={false}>
              <motion.span
                key={isMobileOpen ? 'open' : 'closed'}
                initial={{ opacity: 0, rotate: isMobileOpen ? -90 : 90 }}
                animate={{ opacity: 1, rotate: 0 }}
                exit={{ opacity: 0, rotate: isMobileOpen ? 90 : -90 }}
                transition={{ duration: 0.16, ease: 'easeOut' }}
                className="block"
              >
                {isMobileOpen ? <X className="w-4 h-4 shrink-0" /> : <Menu className="w-4 h-4 shrink-0" />}
              </motion.span>
            </AnimatePresence>
          </button>
        </div>
      </div>

      {/* Desktop Courses Mega-Menu (Centered below pill) */}
      <NavbarCoursesMegaMenu
        isOpen={isMegaMenuOpen}
        onClose={() => setIsMegaMenuOpen(false)}
        activeTab={activeMegaTab}
        onTabChange={setActiveMegaTab}
        categories={categories}
        courses={courses}
        currentLang={currentLang}
        dict={dict}
        toLocale={toLocale}
        localizeHref={localizeHref}
        onMouseEnter={handleMouseEnterCourses}
        onMouseLeave={handleMouseLeaveCourses}
      />

      {/* Mobile Drawer Dropdown with Fluid Hardware-Accelerated Motion */}
      <AnimatePresence>
        {isMobileOpen && (
          <motion.div
            id="mobile-nav-drawer"
            key="mobile-nav-drawer"
            initial={{ opacity: 0, y: -14, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -12, scale: 0.98 }}
            transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="lg:hidden mt-2 mx-1 p-4 rounded-3xl bg-[#F7F4EF]/95 dark:bg-[#121316]/95 backdrop-blur-2xl border border-[#E6DFD5] dark:border-[#22242A] shadow-xl space-y-3 origin-top overflow-hidden"
          >
          {/* Quick Search Button in Mobile Drawer */}
          <button
            type="button"
            onClick={() => {
              setIsMobileOpen(false);
              handleOpenSearch();
            }}
            className="w-full flex items-center justify-between p-2.5 rounded-2xl bg-white dark:bg-[#18191D] border border-zinc-200/80 dark:border-zinc-800 text-xs text-zinc-500 hover:border-[#B85D36]/40 transition-colors"
          >
            <span className="flex items-center gap-2">
              <Search className="w-4 h-4 text-[#B85D36] shrink-0" />
              <span>{dict.nav_search_aria}</span>
            </span>
          </button>

          <div className="grid grid-cols-2 gap-2 text-xs font-medium">
            <Link
              href={localizeHref('/')}
              onClick={() => setIsMobileOpen(false)}
              className="p-2.5 rounded-2xl bg-white dark:bg-[#18191D] border border-zinc-200/80 dark:border-zinc-800 flex items-center gap-2 hover:border-[#B85D36]/40 transition-colors"
            >
              <BookOpen className="w-4 h-4 text-[#B85D36] shrink-0" />
              <span>{dict.nav_home}</span>
            </Link>
            <Link
              href={localizeHref('/courses')}
              onClick={() => setIsMobileOpen(false)}
              className="p-2.5 rounded-2xl bg-white dark:bg-[#18191D] border border-zinc-200/80 dark:border-zinc-800 flex items-center gap-2 hover:border-[#B85D36]/40 transition-colors"
            >
              <Headphones className="w-4 h-4 text-[#B85D36] shrink-0" />
              <span>{dict.nav_courses}</span>
            </Link>
            <Link
              href={localizeHref('/roadmap')}
              onClick={() => setIsMobileOpen(false)}
              className="p-2.5 rounded-2xl bg-white dark:bg-[#18191D] border border-zinc-200/80 dark:border-zinc-800 flex items-center gap-2 hover:border-[#B85D36]/40 transition-colors"
            >
              <Compass className="w-4 h-4 text-[#B85D36] shrink-0" />
              <span>{dict.nav_roadmap}</span>
            </Link>
            <Link
              href={localizeHref('/articles')}
              onClick={() => setIsMobileOpen(false)}
              className="p-2.5 rounded-2xl bg-white dark:bg-[#18191D] border border-zinc-200/80 dark:border-zinc-800 flex items-center gap-2 hover:border-[#B85D36]/40 transition-colors"
            >
              <BookOpen className="w-4 h-4 text-[#B85D36] shrink-0" />
              <span>{dict.nav_articles}</span>
            </Link>
          </div>

          <div className="pt-2 border-t border-zinc-200 dark:border-zinc-800 space-y-2">
            {isAuthLoading ? (
              <div className="w-full h-10 rounded-2xl bg-black/5 dark:bg-white/5 animate-pulse" />
            ) : isAuthenticated ? (
              <>
                {isAdmin && (
                  <Link
                    href={localizeHref('/admin')}
                    onClick={() => setIsMobileOpen(false)}
                    className="w-full py-2.5 px-4 rounded-2xl bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center gap-2 font-bold text-xs"
                  >
                    <ShieldAlert className="w-4 h-4 shrink-0" />
                    <span>{dict.nav_admin}</span>
                  </Link>
                )}
                <Link
                  href={localizeHref('/dashboard')}
                  onClick={() => setIsMobileOpen(false)}
                  className="w-full py-2.5 px-4 rounded-2xl bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center gap-2 font-bold text-xs"
                >
                  <GraduationCap className="w-4 h-4 shrink-0" />
                  <span>{dict.nav_dashboard}</span>
                </Link>
              </>
            ) : (
              <Link
                href={localizeHref('/login')}
                onClick={() => setIsMobileOpen(false)}
                className="w-full py-2.5 px-4 rounded-2xl bg-[#B85D36] text-white flex items-center justify-center gap-2 font-bold text-xs shadow-xs"
              >
                <LogIn className="w-4 h-4 shrink-0" />
                <span>{dict.pill_nav_portal || dict.nav_login}</span>
              </Link>
            )}
          </div>
        </motion.div>
      )}
      </AnimatePresence>
    </header>
  );
};
