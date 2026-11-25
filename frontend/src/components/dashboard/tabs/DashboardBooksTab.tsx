'use client';

import React from 'react';
import Link from 'next/link';
import {
  BookOpen,
  ArrowUpRight,
  Sparkles,
} from 'lucide-react';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { getScholarName } from '@/lib/constants';

interface DashboardBooksTabProps {
  onOpenReader?: (bookId: string) => void;
}

export function DashboardBooksTab({ onOpenReader }: DashboardBooksTabProps) {
  const { books } = useData();
  const { dict, currentLang, localizeHref } = useLanguage();
  const booksList = Object.values(books);

  const bannerTitle = dict.ui_specialized_library_critical_editions;

  const bannerSub = dict.ui_philosophical_treatises_and_monographs;

  return (
    <div className="space-y-6 text-start">
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            {bannerTitle}
          </h2>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-0.5">
            {bannerSub}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {booksList.map((book) => {
          const bookTitle = currentLang === 'en' && book.title_en
            ? book.title_en
            : (currentLang === 'ar' && book.title_ar ? book.title_ar : book.title_fa);

          const bookAuthor = currentLang === 'en'
            ? `Author: ${book.author_en || getScholarName('en')}`
            : currentLang === 'ar'
            ? `المؤلف: ${book.author_ar || getScholarName('ar')}`
            : `مؤلف: ${book.author_fa || getScholarName('fa')}`;

          const bookFormat = currentLang === 'en'
            ? 'Hardcover Edition'
            : currentLang === 'ar'
            ? 'كتاب ورقي (تجليد فاخر)'
            : (book.formatCategory || 'کتاب چاپی (گالینگور)');

          const bookPrice = currentLang === 'en'
            ? (book.price_en || '$38.00')
            : currentLang === 'ar'
            ? (book.price_ar || book.price_fa)
            : book.price_fa;

          const readerBtnLabel = dict.ui_3d_reader;

          const viewBtnLabel = dict.ui_view_book;

          return (
            <div
              key={book.id}
              className="surface-card-interactive rounded-[20px] p-5 sm:p-6 flex flex-col justify-between space-y-4"
            >
              <div className="space-y-2">
                <span className="inline-block px-2.5 py-0.5 rounded-full bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] text-[11px] font-medium">
                  {bookFormat}
                </span>
                <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                  {bookTitle}
                </h3>
                <p className="text-xs text-[#6E655F] dark:text-[#A89F96]">
                  {bookAuthor}
                </p>
              </div>

              <div className="pt-3 border-t border-[#E6DFD5]/60 dark:border-[#2A2622] flex items-center justify-between">
                <span className="text-xs font-bold text-[#B85D36] dark:text-[#E08A63] font-num tabular-nums">{bookPrice}</span>
                <div className="flex items-center gap-2">
                  {onOpenReader && (
                    <button
                      type="button"
                      onClick={() => onOpenReader(book.id)}
                      className="px-3 py-2 rounded-xl surface-inset text-xs text-[#1F1A17] dark:text-[#FAF7F2] hover:bg-[#E6DFD5]/60 dark:hover:bg-[#2A2622] transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/40"
                    >
                      {readerBtnLabel}
                    </button>
                  )}
                  <Link
                    href={localizeHref(`/books/${book.id}`)}
                    className="px-3 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
                  >
                    {viewBtnLabel}
                  </Link>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
