'use client';

import React from 'react';
import Link from 'next/link';
import {
  Menu,
  ShieldCheck,
  User,
  Home,
  Search,
  Settings,
  LogOut,
  ChevronDown,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { getScholarName } from '@/lib/constants';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';

export interface ShellHeaderProps {
  portalType: 'student' | 'admin';
  portalBadge?: string;
  activeTabTitle: string;
  userName?: string;
  userRole?: string;
  userAvatar?: string;
  onOpenMobileNav?: () => void;
  onEditProfile?: () => void;
  onLogout?: () => void;
}

export function ShellHeader({
  portalType,
  portalBadge,
  activeTabTitle,
  userName,
  userRole,
  userAvatar,
  onOpenMobileNav,
  onEditProfile,
  onLogout,
}: ShellHeaderProps) {
  const { dict, currentLang, localizeHref, isRtl } = useLanguage();

  const defaultRole = portalType === 'admin'
    ? (dict.ui_administrator)
    : (dict.ui_student);

  const defaultUserName = userName || (
    portalType === 'admin'
      ? (currentLang === 'en' ? 'Academic Council' : 'هیئت علمی حیات')
      : (currentLang === 'en' ? 'Philosophy Student' : 'دانشجوی حکمت')
  );

  const handleOpenSearch = () => {
    if (typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent('open-command-palette'));
    }
  };

  return (
    <header className="h-16 bg-white/85 dark:bg-[#181614]/85 backdrop-blur-md border-b border-[#E6DFD5]/80 dark:border-[#2A2622] px-4 sm:px-6 flex items-center justify-between z-20 shrink-0 select-none transition-colors">
      {/* Left (RTL Start) Group: Mobile Hamburger + Breadcrumb Title */}
      <div className="flex items-center gap-3 min-w-0">
        {onOpenMobileNav && (
          <button
            type="button"
            onClick={onOpenMobileNav}
            className="lg:hidden w-9 h-9 rounded-xl border border-zinc-200 dark:border-zinc-800 flex items-center justify-center text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition cursor-pointer shrink-0"
            aria-label="Open Navigation Menu"
          >
            <Menu className="w-4 h-4" />
          </button>
        )}

        <div className="flex items-center gap-3 min-w-0">
          <h1 className="text-base font-bold text-zinc-900 dark:text-zinc-50 truncate">
            {activeTabTitle}
          </h1>

          {portalBadge && (
            <span className="hidden md:inline-block px-3 py-0.5 rounded-full text-[11px] font-mono bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/20 shrink-0">
              {portalBadge}
            </span>
          )}
        </div>
      </div>

      {/* Right (RTL End) Group: Scholar Credit, Icon-Only Search, Profile Dropdown */}
      <div className="flex items-center gap-2 sm:gap-3 text-xs shrink-0">
        {/* Scholar Identity Guarantee */}
        <div className="hidden xl:flex items-center gap-2 text-zinc-500 pe-2">
          <ShieldCheck className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
          <span className="font-medium text-zinc-800 dark:text-zinc-200 text-xs">
            {getScholarName(currentLang)}
          </span>
        </div>

        {/* Icon-Only Quick Search Trigger */}
        <button
          type="button"
          onClick={handleOpenSearch}
          className="w-9 h-9 rounded-xl bg-[#EFECE5]/80 dark:bg-[#211E1B] text-[#6E655F] dark:text-[#A89F96] hover:text-[#B85D36] dark:hover:text-[#E08A63] hover:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 transition-all active:scale-95 flex items-center justify-center cursor-pointer"
          title={dict.nav_search_aria}
          aria-label={dict.nav_search_aria}
        >
          <Search className="w-4 h-4" />
        </button>

        {/* User Profile Dropdown */}
        <DropdownMenu dir={isRtl ? 'rtl' : 'ltr'}>
          <DropdownMenuTrigger asChild>
            <button
              type="button"
              className="flex items-center gap-2 ps-2 sm:ps-3 pe-1.5 py-1 rounded-xl border-s border-zinc-200 dark:border-zinc-800 hover:bg-[#F7F4EF] dark:hover:bg-[#211E1B] transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]"
              aria-label={defaultUserName}
            >
              <div className="w-8 h-8 rounded-full bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center font-bold shrink-0 overflow-hidden border border-[#B85D36]/20">
                {userAvatar ? (
                  <img
                    src={userAvatar}
                    alt={defaultUserName}
                    className="w-full h-full object-cover"
                    onError={(e) => {
                      (e.currentTarget as HTMLElement).style.display = 'none';
                    }}
                  />
                ) : (
                  <User className="w-4 h-4" />
                )}
              </div>
              <div className="hidden sm:block text-start leading-tight">
                <span className="text-zinc-800 dark:text-zinc-200 font-medium block truncate max-w-[130px]">
                  {defaultUserName}
                </span>
                <span className="text-[11px] text-zinc-400 block font-mono">
                  {userRole || defaultRole}
                </span>
              </div>
              <ChevronDown className="w-3.5 h-3.5 text-zinc-400 hidden sm:block shrink-0" />
            </button>
          </DropdownMenuTrigger>

          <DropdownMenuContent align="end" sideOffset={8} className="w-52 p-1.5 rounded-2xl shadow-xl">
            <DropdownMenuItem asChild className="rounded-xl px-3 py-2.5 gap-2.5 font-medium">
              <Link href={localizeHref('/')}>
                <Home className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                <span>{dict.ui_main_website}</span>
              </Link>
            </DropdownMenuItem>

            {onEditProfile && (
              <DropdownMenuItem
                onSelect={onEditProfile}
                className="rounded-xl px-3 py-2.5 gap-2.5 font-medium"
              >
                <Settings className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                <span>{dict.ui_edit_profile}</span>
              </DropdownMenuItem>
            )}

            {onLogout && (
              <>
                <DropdownMenuSeparator className="my-1.5" />
                <DropdownMenuItem
                  onSelect={onLogout}
                  className="rounded-xl px-3 py-2.5 gap-2.5 font-bold text-rose-600 dark:text-rose-400 focus:bg-rose-500/10 focus:text-rose-600 dark:focus:text-rose-400"
                >
                  <LogOut className="w-4 h-4 shrink-0" />
                  <span>{dict.ui_sign_out}</span>
                </DropdownMenuItem>
              </>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
