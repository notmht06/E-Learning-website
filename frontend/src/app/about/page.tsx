'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import {
  Send,
  CheckCircle2,
  GraduationCap,
  ExternalLink,
  MessageCircle,
  BookOpen,
  AlertCircle,
} from 'lucide-react';
import { Navbar } from '@/components/Navbar';
import { CartModal } from '@/components/CartModal';
import { useCart } from '@/context/CartContext';
import { useTheme } from '@/context/ThemeContext';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api/v1';

export default function AboutAndContactPage() {
  const { items: cartItems, isOpen: isCartOpen, openCart, closeCart, removeItem } = useCart();
  const { isDark, toggleTheme } = useTheme();
  const { currentLang, localizeHref } = useLanguage();
  const { siteConfig } = useData();

  const scholarName =
    siteConfig?.scholar_name_fa || 'حجت الاسلام دکتر زنجیرزن حسینی';
  const bioTitle =
    siteConfig?.hero_title_fa || 'پایگاه تخصصی حکمت اسلامی و علوم عقلی';
  const bioText =
    siteConfig?.bio_fa ||
    'حجت الاسلام دکتر زنجیرزن حسینی، استاد خارج فقه، اصول، فلسفه و کلام اسلامی، با بیش از دو دهه تدریس در حوزه‌های علمیه و دانشگاه‌های برجسته، به تبیین برهانی معارف الهی اهتمام دارند.';
  const telegramChannel =
    siteConfig?.telegram_channel || 'https://t.me/AlNajmosageb313';
  const telegramSupport =
    siteConfig?.telegram_support || 'https://t.me/Hekkmat7';
  const eitaaChannel =
    siteConfig?.eitaa_channel || 'https://eitaa.com/Hekkmat7';

  const statYears = siteConfig?.stat_years || '+۱۵ سال';
  const statSessions = siteConfig?.stat_sessions || '+۴۵۰ جلسه';
  const statBooks = siteConfig?.stat_books || '۲۱ دوره';
  const statStudents = siteConfig?.stat_students || '+۱,۴۰۰';

  const [contact, setContact] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [sentMessage, setSentMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubscribe = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = contact.trim();
    if (!cleaned) return;
    setSubmitting(true);
    setSentMessage(null);
    setErrorMessage(null);
    try {
      const res = await fetch(`${API_BASE}/auth/subscribe`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ contact: cleaned }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setErrorMessage(data?.detail || data?.message || 'ثبت اطلاعات با خطا مواجه شد. لطفاً دوباره تلاش کنید.');
      } else {
        setSentMessage(data?.message || 'اطلاعات شما با موفقیت در خبرنامه علمی ثبت شد.');
        setContact('');
      }
    } catch {
      setErrorMessage('امکان ارتباط با سرور وجود ندارد. لطفاً کمی بعد دوباره تلاش کنید.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#FAF8F5] dark:bg-[#0C0D0E] text-[#1A1614] dark:text-[#F5F2ED] transition-colors pb-14">
      <Navbar
        isDark={isDark}
        cartCount={cartItems.length}
        onThemeToggle={toggleTheme}
        onOpenCart={openCart}
      />

      <main className="flex-1 max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-10 w-full text-start">
        {/* Section 1: Scholar Biography */}
        <section className="bg-white dark:bg-[#141518] border border-[#E6DFD5] dark:border-[#24262D] rounded-3xl p-6 sm:p-10 grid grid-cols-1 md:grid-cols-12 gap-8 items-center">
          <div className="md:col-span-4 flex flex-col items-center text-center space-y-3">
            <img
              src="/images/ostad_zanjirzan.jpg"
              alt={scholarName}
              className="w-40 h-40 rounded-3xl object-cover border border-[#8A532B]/40"
            />
            <div>
              <h1 className="text-lg font-bold text-[#1A1614] dark:text-[#F5F2ED]">
                {scholarName}
              </h1>
              <p className="text-xs text-[#8A532B] dark:text-[#C58B43] font-bold mt-1">
                استاد سطوح عالی و خارج حوزه علمیه
              </p>
            </div>
          </div>

          <div className="md:col-span-8 space-y-4">
            <span className="px-3 py-1 rounded-lg bg-[#8A532B]/10 text-[#8A532B] dark:text-[#C58B43] text-xs font-bold inline-block border border-[#8A532B]/20">
              معرفی استاد و روش‌شناسی علمی
            </span>
            <h2 className="text-xl font-bold text-[#1A1614] dark:text-[#F5F2ED]">
              {bioTitle}
            </h2>
            <p className="text-xs sm:text-sm text-zinc-700 dark:text-zinc-300 leading-8 text-justify">
              {bioText}
            </p>
            <div className="p-4 rounded-2xl bg-[#FAF8F5] dark:bg-[#181A1F] border border-[#E6DFD5] dark:border-[#24262D] space-y-3">
              <div className="flex items-center gap-2 text-xs font-bold text-[#8A532B] dark:text-[#C58B43]">
                <GraduationCap className="w-4 h-4" />
                <span>سوابق تدریس و پژوهش</span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
                <div className="p-2.5 rounded-xl bg-white dark:bg-[#141518] border border-[#E6DFD5] dark:border-[#24262D]">
                  <span className="block text-sm font-bold font-num text-[#8A532B] dark:text-[#C58B43]">{statYears}</span>
                  <span className="text-[11px] text-zinc-500 dark:text-zinc-400">سابقه تدریس</span>
                </div>
                <div className="p-2.5 rounded-xl bg-white dark:bg-[#141518] border border-[#E6DFD5] dark:border-[#24262D]">
                  <span className="block text-sm font-bold font-num text-[#8A532B] dark:text-[#C58B43]">{statSessions}</span>
                  <span className="text-[11px] text-zinc-500 dark:text-zinc-400">جلسه ثبت‌شده</span>
                </div>
                <div className="p-2.5 rounded-xl bg-white dark:bg-[#141518] border border-[#E6DFD5] dark:border-[#24262D]">
                  <span className="block text-sm font-bold font-num text-[#8A532B] dark:text-[#C58B43]">{statBooks}</span>
                  <span className="text-[11px] text-zinc-500 dark:text-zinc-400">آثار و دوره‌ها</span>
                </div>
                <div className="p-2.5 rounded-xl bg-white dark:bg-[#141518] border border-[#E6DFD5] dark:border-[#24262D]">
                  <span className="block text-sm font-bold font-num text-[#8A532B] dark:text-[#C58B43]">{statStudents}</span>
                  <span className="text-[11px] text-zinc-500 dark:text-zinc-400">پژوهشگر و دانشجو</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Section 2: Official Channels & Newsletter Subscription */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-5 bg-white dark:bg-[#141518] border border-[#E6DFD5] dark:border-[#24262D] rounded-3xl p-6 space-y-5">
            <h3 className="text-base font-bold border-b border-[#E6DFD5] dark:border-[#24262D] pb-3">
              راه‌های ارتباطی و کانال‌های رسمی
            </h3>

            <div className="space-y-3 text-xs">
              <a
                href={telegramSupport}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between gap-3 p-3.5 rounded-2xl bg-[#FAF8F5] dark:bg-[#181A1F] border border-[#E6DFD5] dark:border-[#24262D] hover:border-[#8A532B] transition-colors"
              >
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-xl bg-[#8A532B]/10 text-[#8A532B] dark:text-[#C58B43] flex items-center justify-center shrink-0">
                    <MessageCircle className="w-4 h-4" />
                  </div>
                  <div>
                    <span className="text-zinc-500 dark:text-zinc-400 block">پشتیبانی مستقیم دفتر:</span>
                    <strong className="text-xs text-zinc-900 dark:text-white mt-0.5 block">پیام در تلگرام پشتیبانی</strong>
                  </div>
                </div>
                <ExternalLink className="w-4 h-4 text-[#8A532B] dark:text-[#C58B43] shrink-0" />
              </a>

              <a
                href={telegramChannel}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between gap-3 p-3.5 rounded-2xl bg-[#FAF8F5] dark:bg-[#181A1F] border border-[#E6DFD5] dark:border-[#24262D] hover:border-[#8A532B] transition-colors"
              >
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-xl bg-[#8A532B]/10 text-[#8A532B] dark:text-[#C58B43] flex items-center justify-center shrink-0">
                    <Send className="w-4 h-4" />
                  </div>
                  <div>
                    <span className="text-zinc-500 dark:text-zinc-400 block">کانال رسمی اطلاع‌رسانی:</span>
                    <strong className="text-xs text-zinc-900 dark:text-white mt-0.5 block">کانال تلگرام</strong>
                  </div>
                </div>
                <ExternalLink className="w-4 h-4 text-[#8A532B] dark:text-[#C58B43] shrink-0" />
              </a>

              <a
                href={eitaaChannel}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between gap-3 p-3.5 rounded-2xl bg-[#FAF8F5] dark:bg-[#181A1F] border border-[#E6DFD5] dark:border-[#24262D] hover:border-[#8A532B] transition-colors"
              >
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-xl bg-[#8A532B]/10 text-[#8A532B] dark:text-[#C58B43] flex items-center justify-center shrink-0">
                    <BookOpen className="w-4 h-4" />
                  </div>
                  <div>
                    <span className="text-zinc-500 dark:text-zinc-400 block">پیام‌رسان داخلی:</span>
                    <strong className="text-xs text-zinc-900 dark:text-white mt-0.5 block">کانال ایتا</strong>
                  </div>
                </div>
                <ExternalLink className="w-4 h-4 text-[#8A532B] dark:text-[#C58B43] shrink-0" />
              </a>
            </div>
          </div>

          <form
            onSubmit={handleSubscribe}
            className="lg:col-span-7 bg-white dark:bg-[#141518] border border-[#E6DFD5] dark:border-[#24262D] rounded-3xl p-6 space-y-4"
          >
            <h3 className="text-base font-bold border-b border-[#E6DFD5] dark:border-[#24262D] pb-3">
              عضویت در خبرنامه و اطلاع‌رسانی جلسات جدید
            </h3>

            <p className="text-xs text-zinc-600 dark:text-zinc-300 leading-7">
              شماره تلفن همراه یا پست الکترونیکی خود را ثبت کنید تا زمان آغاز دوره‌ها و جلسات جدید برای شما اطلاع‌رسانی شود. برای طرح پرسش‌های علمی در هر درس می‌توانید از بخش پرسش و پاسخ در صفحه همان دوره استفاده کنید.
            </p>

            {sentMessage && (
              <div className="p-3.5 rounded-2xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300 text-xs font-bold flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{sentMessage}</span>
              </div>
            )}

            {errorMessage && (
              <div className="p-3.5 rounded-2xl bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-800 text-red-800 dark:text-red-300 text-xs font-bold flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{errorMessage}</span>
              </div>
            )}

            <div>
              <label htmlFor="newsletter-contact" className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1.5">
                شماره همراه یا پست الکترونیکی:
              </label>
              <input
                id="newsletter-contact"
                type="text"
                dir="ltr"
                required
                value={contact}
                onChange={(e) => setContact(e.target.value)}
                placeholder="شماره همراه یا نشانی ایمیل خود را وارد کنید"
                className="w-full px-3.5 py-2.5 rounded-xl bg-[#FAF8F5] dark:bg-[#181A1F] border border-[#E6DFD5] dark:border-[#24262D] text-base sm:text-xs font-num font-bold outline-none focus:border-[#8A532B] placeholder:text-end"
              />
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="submit"
                disabled={submitting}
                className="px-6 py-3 rounded-xl bg-[#8A532B] hover:bg-[#704221] disabled:opacity-60 text-white text-xs font-bold flex items-center gap-2 cursor-pointer transition-colors"
              >
                <Send className="w-3.5 h-3.5" />
                <span>{submitting ? 'در حال ثبت...' : 'ثبت در خبرنامه'}</span>
              </button>
              <Link
                href={localizeHref('/courses')}
                className="px-5 py-3 rounded-xl border border-[#E6DFD5] dark:border-[#24262D] hover:border-[#8A532B] text-xs font-bold transition-colors"
              >
                مشاهده دوره‌ها
              </Link>
            </div>
          </form>
        </section>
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
