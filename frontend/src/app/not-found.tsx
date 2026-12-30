'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowLeft, ArrowRight, RotateCcw, Search } from 'lucide-react';
import { Navbar } from '@/components/Navbar';
import { useLanguage } from '@/context/LanguageContext';

export default function NotFoundPage() {
  const router = useRouter();
  const { currentLang, dict, localizeHref } = useLanguage();
  const [searchQuery, setSearchQuery] = useState('');

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const query = searchQuery.trim();
    if (!query) return;
    router.push(localizeHref(`/courses?q=${encodeURIComponent(query)}`));
  };

  const quickLinks = [
    { label: dict.not_found_link_courses, href: '/courses' },
    { label: dict.not_found_link_lectures, href: '/lectures' },
    { label: dict.not_found_link_articles, href: '/articles' },
    { label: dict.not_found_link_contact, href: '/contact' },
  ];

  const ArrowIcon = currentLang === 'en' ? ArrowRight : ArrowLeft;

  return (
    <div className="min-h-screen flex flex-col bg-[#F7F4EF] dark:bg-[#1F1A17] text-[#1F1A17] dark:text-[#FAF7F2] transition-colors selection:bg-[#B85D36]/20 selection:text-[#B85D36]">
      <Navbar />

      <main className="flex-1 w-full max-w-2xl mx-auto px-4 sm:px-6 py-16 sm:py-24 flex flex-col items-center justify-center text-center">
        <p
          aria-hidden="true"
          className="text-7xl sm:text-8xl font-bold font-num tabular-nums text-[#B85D36] dark:text-[#E08A63] leading-none mb-5 select-none"
        >
          ۴۰۴
        </p>

        <h1 className="text-2xl sm:text-3xl font-bold text-[#1F1A17] dark:text-[#FAF7F2] leading-snug mb-3">
          {dict.not_found_title}
        </h1>

        <p className="text-sm sm:text-base text-[#6E655F] dark:text-[#A89F96] leading-relaxed max-w-lg text-balance mb-8">
          {dict.not_found_desc}
        </p>

        <form
          onSubmit={handleSearch}
          className="w-full max-w-md mb-7 flex items-center bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-2xl p-1.5 shadow-2xs focus-within:border-[#B85D36] dark:focus-within:border-[#E08A63] transition-colors"
        >
          <span className="ps-3 pe-1.5 text-zinc-400 shrink-0">
            <Search className="w-4 h-4" />
          </span>
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={dict.not_found_search_placeholder}
            aria-label={dict.not_found_search_placeholder}
            className="flex-1 min-w-0 bg-transparent border-none outline-none text-sm text-[#1F1A17] dark:text-[#FAF7F2] placeholder:text-[#8E847C] dark:placeholder:text-[#8E847C] px-2 py-2 text-start"
          />
          <button
            type="submit"
            className="px-4 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] dark:bg-[#E08A63] dark:text-[#1F1A17] dark:hover:bg-[#EA9B76] text-white text-xs sm:text-sm font-bold transition-colors shrink-0 cursor-pointer"
          >
            {dict.not_found_search_btn}
          </button>
        </form>

        <div className="flex flex-wrap items-center justify-center gap-3 mb-10">
          <Link
            href={localizeHref('/')}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] dark:bg-[#E08A63] dark:text-[#1F1A17] dark:hover:bg-[#EA9B76] text-white text-xs sm:text-sm font-bold transition-colors shadow-xs"
          >
            <span>{dict.not_found_home_btn}</span>
            <ArrowIcon className="w-4 h-4" />
          </Link>

          <button
            type="button"
            onClick={() => router.back()}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] hover:border-[#B85D36]/55 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/55 dark:hover:bg-[#241B16] text-[#1F1A17] dark:text-[#FAF7F2] text-xs sm:text-sm font-medium transition-colors cursor-pointer"
          >
            <RotateCcw className="w-4 h-4 text-[#6E655F] dark:text-[#A89F96]" />
            <span>{dict.not_found_back_btn}</span>
          </button>
        </div>

        <nav
          aria-label="لینک‌های مفید"
          className="flex flex-wrap items-center justify-center gap-2 pt-6 border-t border-[#E6DFD5] dark:border-[#2A2622] w-full max-w-md"
        >
          {quickLinks.map((item) => (
            <Link
              key={item.href}
              href={localizeHref(item.href)}
              className="inline-flex items-center rounded-xl border border-transparent px-3 py-1.5 text-xs sm:text-sm font-medium text-[#6E655F] dark:text-[#A89F96] transition-colors duration-200 hover:border-[#B85D36]/45 hover:bg-[#FBF0EB] hover:text-[#B85D36] dark:hover:border-[#E08A63]/45 dark:hover:bg-[#E08A63]/10 dark:hover:text-[#E08A63] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35"
            >
              {item.label}
            </Link>
          ))}
        </nav>
      </main>
    </div>
  );
}
