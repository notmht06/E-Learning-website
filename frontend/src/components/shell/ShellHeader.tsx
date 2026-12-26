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
            className="lg:hidden w-9 h-9 rounded-xl border border-zinc-200 dark:border-zinc-800 flex items-center justify-center text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-all duration-150 active:scale-95 cursor-pointer shrink-0"
            aria-label="Open Navigation Menu"
          >
            <Menu className="w-4 h-4" />
          </button>
        )}

        <div className="flex items-center gap-3 min-w-0">
          <h1 className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2] truncate">
            {activeTabTitle}
          </h1>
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
        <DropdownMenu modal={false} dir={isRtl ? 'rtl' : 'ltr'}>
          <DropdownMenuTrigger asChild>
            <button
              type="button"
              className="group flex items-center gap-2 ps-2 sm:ps-3 pe-1.5 py-1 rounded-xl border-s border-zinc-200 dark:border-zinc-800 hover:bg-[#F7F4EF] dark:hover:bg-[#211E1B] transition-all duration-150 active:scale-[0.98] cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]"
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
              <ChevronDown className="w-3.5 h-3.5 text-zinc-400 hidden sm:block shrink-0 transition-transform duration-200 ease-out group-data-[state=open]:rotate-180" />
            </button>
          </DropdownMenuTrigger>

          <DropdownMenuContent
            align="end"
            sideOffset={8}
            className="w-52 p-1.5 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] shadow-xl text-[#1F1A17] dark:text-[#FAF7F2]"
          >
            <DropdownMenuItem
              asChild
              className="group rounded-xl px-3 py-2.5 gap-2.5 font-medium text-[#1F1A17] dark:text-[#FAF7F2] hover:bg-[#FBF0EB] focus:bg-[#FBF0EB] data-[highlighted]:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 dark:focus:bg-[#E08A63]/15 dark:data-[highlighted]:bg-[#E08A63]/15 transition-colors cursor-pointer"
            >
              <Link href={localizeHref('/')} className="flex items-center gap-2.5 w-full">
                <Home className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                <span className="leading-none text-[#1F1A17] dark:text-[#FAF7F2] group-hover:text-[#B85D36] group-focus:text-[#B85D36] group-data-[highlighted]:text-[#B85D36] dark:group-hover:text-[#E08A63] dark:group-data-[highlighted]:text-[#E08A63] transition-colors">
                  {dict.nav_home || 'صفحه اصلی'}
                </span>
              </Link>
            </DropdownMenuItem>

            {onEditProfile && (
              <DropdownMenuItem
                onSelect={onEditProfile}
                className="group rounded-xl px-3 py-2.5 gap-2.5 font-medium text-[#1F1A17] dark:text-[#FAF7F2] hover:bg-[#FBF0EB] focus:bg-[#FBF0EB] data-[highlighted]:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 dark:focus:bg-[#E08A63]/15 dark:data-[highlighted]:bg-[#E08A63]/15 transition-colors cursor-pointer"
              >
                <Settings className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                <span className="leading-none text-[#1F1A17] dark:text-[#FAF7F2] group-hover:text-[#B85D36] group-focus:text-[#B85D36] group-data-[highlighted]:text-[#B85D36] dark:group-hover:text-[#E08A63] dark:group-data-[highlighted]:text-[#E08A63] transition-colors">
                  {dict.ui_edit_profile}
                </span>
              </DropdownMenuItem>
            )}

            {onLogout && (
              <>
                <DropdownMenuSeparator className="my-1.5 bg-[#E6DFD5]/70 dark:bg-[#2A2622]" />
                <DropdownMenuItem
                  onSelect={onLogout}
                  className="group rounded-xl px-3 py-2.5 gap-2.5 font-bold text-[#B85D36] dark:text-[#E08A63] hover:bg-[#FBF0EB] focus:bg-[#FBF0EB] data-[highlighted]:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 dark:focus:bg-[#E08A63]/15 dark:data-[highlighted]:bg-[#E08A63]/15 transition-colors cursor-pointer"
                >
                  <LogOut className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                  <span className="leading-none text-[#B85D36] dark:text-[#E08A63] group-hover:text-[#9E4B28] group-data-[highlighted]:text-[#9E4B28] dark:group-hover:text-[#E08A63]">
                    {dict.ui_sign_out}
                  </span>
                </DropdownMenuItem>
              </>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
