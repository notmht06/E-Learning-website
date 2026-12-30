'use client';

import React from 'react';
import Link from 'next/link';
import { FileText, RefreshCw, Info } from 'lucide-react';
import { Navbar } from '@/components/Navbar';
import { CartModal } from '@/components/CartModal';
import { useCart } from '@/context/CartContext';
import { useTheme } from '@/context/ThemeContext';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';

export default function TermsPage() {
  const { items: cartItems, isOpen: isCartOpen, openCart, closeCart, removeItem } = useCart();
  const { isDark, toggleTheme } = useTheme();
  const { currentLang, localizeHref } = useLanguage();
  const { siteConfig } = useData();

  const termsText = String(siteConfig?.terms_text_fa || '').trim();
  const refundText = String(siteConfig?.refund_policy_fa || '').trim();

  return (
    <div className="min-h-screen flex flex-col bg-[#F7F4EF] dark:bg-[#11100E] text-[#1F1A17] dark:text-[#FAF7F2] transition-colors pb-16">
      <Navbar
        isDark={isDark}
        cartCount={cartItems.length}
        onThemeToggle={toggleTheme}
        onOpenCart={openCart}
      />

      <main className="flex-1 max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-6 w-full text-start">
        <header className="space-y-2">
          <h1 className="text-xl sm:text-2xl font-bold leading-snug">
            قوانین استفاده و شرایط بازپرداخت
          </h1>
          <p className="text-xs sm:text-sm text-[#6E655F] dark:text-[#A89F96] leading-relaxed">
            پایگاه رسمی حجت الاسلام دکتر زنجیرزن حسینی — متن این صفحه مستقیماً در پنل مدیریت تنظیم می‌شود.
          </p>
        </header>

        <section className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-2xl p-6 sm:p-8 space-y-4">
          <h2 className="text-base font-bold pb-3 border-b border-[#E6DFD5] dark:border-[#2A2622] flex items-center gap-2">
            <FileText className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <span>قوانین و مقررات استفاده</span>
          </h2>
          {termsText ? (
            <div className="text-xs sm:text-sm text-[#1F1A17] dark:text-[#FAF7F2] leading-8 whitespace-pre-line text-justify">
              {termsText}
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-[#EFECE5]/60 dark:bg-[#211E1B] border border-[#E6DFD5] dark:border-[#2A2622] flex items-start gap-3 text-xs text-[#6E655F] dark:text-[#A89F96] leading-relaxed">
              <Info className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0 mt-0.5" />
              <span>متن قوانین و مقررات استفاده هنوز در پنل مدیریت ثبت نشده است.</span>
            </div>
          )}
        </section>

        <section className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-2xl p-6 sm:p-8 space-y-4">
          <h2 className="text-base font-bold pb-3 border-b border-[#E6DFD5] dark:border-[#2A2622] flex items-center gap-2">
            <RefreshCw className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <span>شرایط انصراف و بازپرداخت وجه</span>
          </h2>
          {refundText ? (
            <div className="text-xs sm:text-sm text-[#1F1A17] dark:text-[#FAF7F2] leading-8 whitespace-pre-line text-justify">
              {refundText}
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-[#EFECE5]/60 dark:bg-[#211E1B] border border-[#E6DFD5] dark:border-[#2A2622] flex items-start gap-3 text-xs text-[#6E655F] dark:text-[#A89F96] leading-relaxed">
              <Info className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0 mt-0.5" />
              <span>متن شرایط انصراف و بازپرداخت وجه هنوز در پنل مدیریت ثبت نشده است.</span>
            </div>
          )}
        </section>

        <div className="flex flex-wrap items-center gap-3 text-xs sm:text-sm font-bold text-[#B85D36] dark:text-[#E08A63]">
          <Link
            href={localizeHref('/contact')}
            className="inline-flex items-center rounded-xl border border-[#E6DFD5] dark:border-[#2A2622] bg-white/80 dark:bg-[#181614] px-3.5 py-2 transition-colors duration-200 hover:border-[#B85D36]/55 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/55 dark:hover:bg-[#241B16] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35"
          >
            تماس با ما
          </Link>
          <Link
            href={localizeHref('/about')}
            className="inline-flex items-center rounded-xl border border-[#E6DFD5] dark:border-[#2A2622] bg-white/80 dark:bg-[#181614] px-3.5 py-2 transition-colors duration-200 hover:border-[#B85D36]/55 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/55 dark:hover:bg-[#241B16] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35"
          >
            درباره استاد و پایگاه
          </Link>
        </div>
      </main>

      <CartModal
        isOpen={isCartOpen}
        items={cartItems}
        currentLang={currentLang}
        onClose={closeCart}
        onRemoveItem={removeItem}
      />
    </div>
  );
}
