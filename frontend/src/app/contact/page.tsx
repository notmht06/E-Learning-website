'use client';

import React from 'react';
import Link from 'next/link';
import { Phone, Mail, MapPin, Clock, User, Send, MessageCircle, ExternalLink, Info } from 'lucide-react';
import { Navbar } from '@/components/Navbar';
import { CartModal } from '@/components/CartModal';
import { useCart } from '@/context/CartContext';
import { useTheme } from '@/context/ThemeContext';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';

export default function ContactPage() {
  const { items: cartItems, isOpen: isCartOpen, openCart, closeCart, removeItem } = useCart();
  const { isDark, toggleTheme } = useTheme();
  const { currentLang, localizeHref } = useLanguage();
  const { siteConfig } = useData();

  const ownerName = String(siteConfig?.contact_owner_name || '').trim();
  const phone = String(siteConfig?.contact_phone || '').trim();
  const hours = String(siteConfig?.contact_hours || '').trim();
  const email = String(siteConfig?.contact_email || '').trim();
  const address = String(siteConfig?.contact_address || '').trim();
  const postalCode = String(siteConfig?.contact_postal_code || '').trim();

  const telegramSupport = String(siteConfig?.telegram_support || '').trim();
  const telegramChannel = String(siteConfig?.telegram_channel || '').trim();
  const eitaaChannel = String(siteConfig?.eitaa_channel || '').trim();

  const fields = [
    { label: 'صاحب امتیاز / مسئول پاسخ‌گویی', value: ownerName, icon: User, dir: 'rtl' as const },
    { label: 'تلفن تماس', value: phone, icon: Phone, dir: 'ltr' as const },
    { label: 'ساعت پاسخ‌گویی', value: hours, icon: Clock, dir: 'rtl' as const },
    { label: 'پست الکترونیکی رسمی', value: email, icon: Mail, dir: 'ltr' as const },
    { label: 'نشانی پستی', value: address, icon: MapPin, dir: 'rtl' as const },
    { label: 'کد پستی', value: postalCode, icon: MapPin, dir: 'ltr' as const },
  ].filter((f) => Boolean(f.value));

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
            تماس با پایگاه رسمی حجت الاسلام دکتر زنجیرزن حسینی
          </h1>
          <p className="text-xs sm:text-sm text-[#6E655F] dark:text-[#A89F96] leading-relaxed">
            اطلاعات رسمی تماس و پشتیبانی این پایگاه مستقیماً از پنل مدیریت ثبت و به‌روزرسانی می‌شود.
          </p>
        </header>

        <section className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-2xl p-6 sm:p-8 space-y-4">
          <h2 className="text-base font-bold pb-3 border-b border-[#E6DFD5] dark:border-[#2A2622]">
            مشخصات تماس رسمی
          </h2>

          {fields.length === 0 ? (
            <div className="p-4 rounded-xl bg-[#EFECE5]/60 dark:bg-[#211E1B] border border-[#E6DFD5] dark:border-[#2A2622] flex items-start gap-3 text-xs text-[#6E655F] dark:text-[#A89F96] leading-relaxed">
              <Info className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0 mt-0.5" />
              <span>
                اطلاعات تماس رسمی (تلفن، ایمیل، نشانی پستی و ساعت پاسخ‌گویی) هنوز در پنل مدیریت ثبت نشده است.
              </span>
            </div>
          ) : (
            <dl className="divide-y divide-[#E6DFD5]/70 dark:divide-[#2A2622]">
              {fields.map((item) => {
                const Icon = item.icon;
                return (
                  <div key={item.label} className="py-3.5 flex flex-col sm:flex-row sm:items-center gap-1.5 sm:gap-4 text-xs sm:text-sm">
                    <dt className="flex items-center gap-2 text-[#6E655F] dark:text-[#A89F96] sm:w-52 shrink-0">
                      <Icon className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                      <span>{item.label}</span>
                    </dt>
                    <dd
                      dir={item.dir}
                      className="font-bold text-[#1F1A17] dark:text-[#FAF7F2] font-num break-words text-start"
                    >
                      {item.value}
                    </dd>
                  </div>
                );
              })}
            </dl>
          )}
        </section>

        {(telegramSupport || telegramChannel || eitaaChannel) && (
          <section className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-2xl p-6 sm:p-8 space-y-4">
            <h2 className="text-base font-bold pb-3 border-b border-[#E6DFD5] dark:border-[#2A2622]">
              کانال‌های ارتباطی و اطلاع‌رسانی
            </h2>
            <div className="space-y-3 text-xs sm:text-sm">
              {telegramSupport && (
                <a
                  href={telegramSupport}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center justify-between gap-3 p-3.5 rounded-xl bg-[#F7F4EF] dark:bg-[#211E1B] border border-[#E6DFD5] dark:border-[#2A2622] hover:border-[#B85D36] transition-colors"
                >
                  <span className="flex items-center gap-2 font-bold">
                    <MessageCircle className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
                    <span>پشتیبانی تلگرام</span>
                  </span>
                  <ExternalLink className="w-4 h-4 text-[#6E655F]" />
                </a>
              )}
              {telegramChannel && (
                <a
                  href={telegramChannel}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center justify-between gap-3 p-3.5 rounded-xl bg-[#F7F4EF] dark:bg-[#211E1B] border border-[#E6DFD5] dark:border-[#2A2622] hover:border-[#B85D36] transition-colors"
                >
                  <span className="flex items-center gap-2 font-bold">
                    <Send className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
                    <span>کانال رسمی تلگرام</span>
                  </span>
                  <ExternalLink className="w-4 h-4 text-[#6E655F]" />
                </a>
              )}
              {eitaaChannel && (
                <a
                  href={eitaaChannel}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center justify-between gap-3 p-3.5 rounded-xl bg-[#F7F4EF] dark:bg-[#211E1B] border border-[#E6DFD5] dark:border-[#2A2622] hover:border-[#B85D36] transition-colors"
                >
                  <span className="flex items-center gap-2 font-bold">
                    <MessageCircle className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
                    <span>کانال ایتا</span>
                  </span>
                  <ExternalLink className="w-4 h-4 text-[#6E655F]" />
                </a>
              )}
            </div>
          </section>
        )}

        <div className="flex flex-wrap items-center gap-3 text-xs sm:text-sm font-bold text-[#B85D36] dark:text-[#E08A63]">
          <Link
            href={localizeHref('/about')}
            className="inline-flex items-center rounded-xl border border-[#E6DFD5] dark:border-[#2A2622] bg-white/80 dark:bg-[#181614] px-3.5 py-2 transition-colors duration-200 hover:border-[#B85D36]/55 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/55 dark:hover:bg-[#241B16] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35"
          >
            درباره استاد و پایگاه
          </Link>
          <Link
            href={localizeHref('/terms')}
            className="inline-flex items-center rounded-xl border border-[#E6DFD5] dark:border-[#2A2622] bg-white/80 dark:bg-[#181614] px-3.5 py-2 transition-colors duration-200 hover:border-[#B85D36]/55 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/55 dark:hover:bg-[#241B16] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35"
          >
            قوانین استفاده و شرایط بازپرداخت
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
