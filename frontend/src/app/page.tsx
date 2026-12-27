'use client';

import React from 'react';
import Link from 'next/link';
import { Navbar } from '@/components/Navbar';
import {
  VibeFarsiHero,
  VibeFarsiMarquee,
  CourseCategoryCarousel,
  LatestArticlesHomeSection,
} from '@/components/home';
import { CourseCatalogBento } from '@/components/CourseCatalogBento';
import { ScholarDispatchBento } from '@/components/ScholarDispatchBento';
import { CartModal } from '@/components/CartModal';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';
import { useCart } from '@/context/CartContext';
import { getScholarName } from '@/lib/constants';

export default function HomePage() {
  const { currentLang, dict, localizeHref } = useLanguage();
  const { courses, categories, siteConfig } = useData();
  const {
    items: cartItems,
    isOpen: isCartOpen,
    openCart,
    closeCart,
    addItem,
    removeItem,
  } = useCart();

  const handleAddToBag = (book: any) => {
    addItem({
      id: book.id || `book-${Date.now()}`,
      title: book.title_fa || book.title,
      price: book.price_fa || book.price,
      type: 'book',
      itemType: 'book_physical',
    });
  };

  const allCourses = Object.values(courses);

  return (
    <div className="min-h-screen flex flex-col selection:bg-[#B85D36]/20 selection:text-[#B85D36] dark:selection:text-[#E08A63] bg-[#F7F4EF] dark:bg-[#1F1A17] text-[#18181B] dark:text-[#F4F4F6] transition-colors duration-200 font-sans antialiased">
      {/* 1. Floating Capsule Header Navigation */}
      <Navbar
        cartCount={cartItems.length}
        onOpenCart={openCart}
      />

      {/* 2. Main Content Layout (Clean Editorial Architecture) */}
      <main className="flex-1 space-y-10 sm:space-y-14 pb-16">
        {/* SECTION 1: Masterpiece Hero Banner with Instant Search & CTAs */}
        <VibeFarsiHero />

        {/* SECTION 2: 4 Counter Stats Bar */}
        <VibeFarsiMarquee />

        {/* SECTION 3: 8 Academic Branches Category Carousel */}
        <CourseCategoryCarousel />

        {/* SECTION 4: Featured & Masterpiece Courses Catalog */}
        <CourseCatalogBento
          courses={allCourses}
          categories={categories}
          onAddToCart={handleAddToBag}
        />

        {/* SECTION 5: Scholar Latest Research Articles & Treatises */}
        <LatestArticlesHomeSection />

        {/* SECTION 6: Scholar Dispatch Newsletter Banner */}
        <ScholarDispatchBento />
      </main>

      {/* Editorial Clean Footer */}
      <footer className="border-t border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#101114] py-8 px-4 sm:px-6 text-start">
        <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="space-y-0.5 text-center sm:text-start">
            <h4 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
              {dict.scholar_full_title || getScholarName(currentLang)}
            </h4>
            <p className="text-xs text-zinc-500 dark:text-zinc-400">
              {siteConfig?.footer_copyright_fa || dict.footer_tagline}
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-5 text-[13px] sm:text-sm text-zinc-600 dark:text-zinc-400 font-medium">
            <Link href={localizeHref('/lectures')} className="hover:text-[#B85D36] dark:hover:text-[#E08A63] transition duration-200">
              {dict.nav_lectures_sessions || 'دروس و نشست‌ها'}
            </Link>
            <Link href={localizeHref('/courses')} className="hover:text-[#B85D36] dark:hover:text-[#E08A63] transition duration-200">
              {dict.nav_courses}
            </Link>
            <Link href={localizeHref('/articles')} className="hover:text-[#B85D36] dark:hover:text-[#E08A63] transition duration-200">
              {dict.nav_articles}
            </Link>
            <Link href={localizeHref('/roadmap')} className="hover:text-[#B85D36] dark:hover:text-[#E08A63] transition duration-200">
              {dict.nav_roadmap}
            </Link>
            <Link href={localizeHref('/about')} className="hover:text-[#B85D36] dark:hover:text-[#E08A63] transition duration-200">
              درباره ما
            </Link>
            <Link href={localizeHref('/contact')} className="hover:text-[#B85D36] dark:hover:text-[#E08A63] transition duration-200">
              تماس با ما
            </Link>
            <Link href={localizeHref('/terms')} className="hover:text-[#B85D36] dark:hover:text-[#E08A63] transition duration-200">
              قوانین و بازپرداخت
            </Link>
          </div>

          <div className="shrink-0">
            {typeof siteConfig?.enamad_verify_url === 'string' &&
            siteConfig.enamad_verify_url.startsWith('https://trustseal.enamad.ir/') ? (
              <a
                href={siteConfig.enamad_verify_url}
                target="_blank"
                rel="noopener noreferrer"
                referrerPolicy="origin"
                className="inline-flex flex-col items-center justify-center w-20 h-20 rounded-xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5] dark:bg-[#181614] px-2 text-center text-[10px] font-bold text-[#1F1A17] dark:text-[#FAF7F2] hover:border-[#B85D36] transition-colors"
              >
                <span>نماد اعتماد</span>
                <span className="text-[#B85D36] dark:text-[#E08A63]">اینماد</span>
              </a>
            ) : (
              <div
                aria-label="جایگاه نماد اعتماد الکترونیکی (اینماد)"
                className="inline-flex flex-col items-center justify-center w-20 h-20 rounded-xl border border-dashed border-[#D6CEC2] dark:border-[#332E29] bg-[#FAF8F5] dark:bg-[#181614] px-2 text-center text-[10px] text-[#6E655F] dark:text-[#A89F96] leading-tight"
              >
                <span>جایگاه</span>
                <span className="font-bold">اینماد</span>
              </div>
            )}
          </div>
        </div>
      </footer>

      {/* Cart Drawer */}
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
