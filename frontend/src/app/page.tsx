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
    <div className="min-h-screen flex flex-col selection:bg-[#1B3B6F]/20 selection:text-[#1B3B6F] dark:selection:text-[#6B94E8] bg-[#FFFFFF] dark:bg-[#0C0D0E] text-[#18181B] dark:text-[#F4F4F6] transition-colors duration-200 font-sans antialiased">
      {/* 1. Floating Capsule Header Navigation */}
      <Navbar
        cartCount={cartItems.length}
        onOpenCart={openCart}
      />

      {/* 2. Main Content Layout (Lapis & Ivory Alternating Bands) */}
      <main className="flex-1">
        {/* SECTION 1: Minimalist Hero Banner with Instant Search & CTAs */}
        <VibeFarsiHero />

        {/* SECTION 2: 4 Editorial Stats Strip */}
        <VibeFarsiMarquee />

        {/* SECTION 3: 8 Academic Branches Category Carousel */}
        <div className="py-10 sm:py-12 bg-white dark:bg-[#0C0D0E]">
          <CourseCategoryCarousel />
        </div>

        {/* SECTION 4: Featured & Masterpiece Courses Catalog */}
        <div className="py-10 sm:py-14 bg-[#F6F7F9] dark:bg-[#111215] border-y border-[#E5E7EB] dark:border-[#22242A]">
          <CourseCatalogBento
            courses={allCourses}
            categories={categories}
            onAddToCart={handleAddToBag}
          />
        </div>

        {/* SECTION 5: Scholar Latest Research Articles & Treatises */}
        <div className="py-10 sm:py-14 bg-white dark:bg-[#0C0D0E]">
          <LatestArticlesHomeSection />
        </div>

        {/* SECTION 6: Scholar Dispatch Newsletter Banner */}
        <div className="py-10 sm:py-12 bg-[#F6F7F9] dark:bg-[#111215] border-t border-[#E5E7EB] dark:border-[#22242A]">
          <ScholarDispatchBento />
        </div>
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

          <div className="flex flex-wrap items-center justify-center gap-6 text-[13px] sm:text-sm text-zinc-600 dark:text-zinc-400 font-medium">
            <Link href={localizeHref('/lectures')} className="hover:text-[#1B3B6F] dark:hover:text-[#6B94E8] transition duration-200">
              {dict.nav_lectures_sessions || 'دروس و نشست‌ها'}
            </Link>
            <Link href={localizeHref('/courses')} className="hover:text-[#1B3B6F] dark:hover:text-[#6B94E8] transition duration-200">
              {dict.nav_courses}
            </Link>
            <Link href={localizeHref('/articles')} className="hover:text-[#1B3B6F] dark:hover:text-[#6B94E8] transition duration-200">
              {dict.nav_articles}
            </Link>
            <Link href={localizeHref('/roadmap')} className="hover:text-[#1B3B6F] dark:hover:text-[#6B94E8] transition duration-200">
              {dict.nav_roadmap}
            </Link>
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
