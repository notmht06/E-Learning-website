'use client';

import React, { useState, useEffect } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  Settings,
  Save,
  Globe,
  MessageSquare,
  Shield,
  Layers,
  Sparkles,
  CheckCircle2,
  AlertCircle,
  HelpCircle,
  ArrowUpRight,
  Eye,
  BellRing,
} from 'lucide-react';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { toast } from 'sonner';
import { DiscreteTabs } from '@/components/ui/DiscreteTabs';
import { ThemedSelect } from '@/components/ui/ThemedSelect';
import { FileUploadProgress, type UploadProgressItem } from '@/components/ui/FileUploadProgress';

export function AdminSettingsTab() {
  const { siteConfig, updateSiteConfig } = useData();
  const { dict } = useLanguage();

  const [activeSection, setActiveSection] = useState<'hero' | 'bio' | 'links' | 'legal' | 'ai'>('hero');
  const [formData, setFormData] = useState<Record<string, any>>({ ...siteConfig });
  const [isSaving, setIsSaving] = useState(false);
  const [isUploadingAvatar, setIsUploadingAvatar] = useState(false);
  const [avatarUploadItem, setAvatarUploadItem] = useState<UploadProgressItem | null>(null);
  const reduceMotion = useReducedMotion() ?? false;

  const handleAvatarUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const ext = file.name.split('.').pop()?.toLowerCase() || 'jpg';
    setIsUploadingAvatar(true);
    setAvatarUploadItem({
      id: `avatar-${Date.now()}`,
      name: file.name.replace(/\.[^/.]+$/, ''),
      ext,
      bytes: file.size,
      status: 'uploading',
      progress: 5,
      mediaKind: 'image',
    });
    try {
      const { apiClient } = await import('@/services/apiClient');
      const res = await apiClient.admin.uploadMedia(file, (pct) => {
        setAvatarUploadItem((prev) => (prev ? { ...prev, status: 'uploading', progress: pct } : prev));
      });
      if (res?.file_url) {
        const apiOrigin = (process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api/v1').replace(/\/api\/v1\/?$/, '');
        const fullUrl = res.file_url.startsWith('/static/') ? `${apiOrigin}${res.file_url}` : res.file_url;
        setFormData((prev: any) => ({ ...prev, scholar_avatar: fullUrl }));
        setAvatarUploadItem((prev) => (prev ? { ...prev, status: 'success', progress: 100 } : prev));
        toast.success('تصویر جدید استاد با موفقیت بارگذاری شد.');
      }
    } catch (err: any) {
      console.error('Avatar upload error:', err);
      setAvatarUploadItem((prev) =>
        prev ? { ...prev, status: 'error', errorMessage: err?.message || 'خطا در بارگذاری تصویر' } : prev
      );
      toast.error('خطا در بارگذاری تصویر');
    } finally {
      setIsUploadingAvatar(false);
    }
  };

  useEffect(() => {
    if (siteConfig && Object.keys(siteConfig).length > 0) {
      setFormData({ ...siteConfig });
    }
  }, [siteConfig]);

  const handleChange = (key: string, value: any) => {
    setFormData((prev) => ({ ...prev, [key]: value }));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      // Always enforce official scholar identity
      const payload = {
        ...formData,
        scholar_name_fa: 'حجت الاسلام دکتر زنجیرزن حسینی',
        scholar_name_ar: 'حجة الإسلام الدكتور زنجير زن حسيني',
        scholar_name_en: 'Hojjat al-Islam Dr. Zanjirzan Hosseini',
      };
      await updateSiteConfig(payload);
    } catch (err) {
      console.error('Failed to save settings:', err);
      toast.error('خطا در ذخیره تنظیمات');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="space-y-6 text-start">
      {/* Top Header */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div>
          <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] flex items-center gap-2">
            <Settings className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <span>تنظیمات سراسری پایگاه و سامانه مدیریت محتوا</span>
          </h2>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-1">
            ویرایش مستقیم عنوان صفحه اول، بنر اعلانات، زندگینامه، پیوندهای شبکه‌های ارتباطی و تنظیمات دستیار هوش مصنوعی
          </p>
        </div>

        <button
          type="button"
          onClick={handleSave}
          disabled={isSaving}
          className="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold shadow-xs transition active:scale-95 flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50 shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
        >
          <Save className="w-4 h-4" />
          <span>{isSaving ? 'در حال ذخیره...' : 'ذخیره سراسری تنظیمات'}</span>
        </button>
      </div>

      {/* Settings Navigation Tabs */}
      <DiscreteTabs
        items={[
          { id: 'hero', label: 'صفحه نخست و نوار اعلان', icon: Globe },
          { id: 'bio', label: 'زندگینامه و آماره‌های پلتفرم', icon: Layers },
          { id: 'links', label: 'راه‌های ارتباطی و پخش زنده', icon: MessageSquare },
          { id: 'legal', label: 'تماس، قوانین و اینماد', icon: Shield },
          { id: 'ai', label: 'تنظیمات دستیار هوشمند', icon: Sparkles },
        ]}
        value={activeSection}
        onChange={(id) => setActiveSection(id as 'hero' | 'bio' | 'links' | 'legal' | 'ai')}
        ariaLabel="بخش‌های تنظیمات سامانه"
        className="flex-wrap"
      />

      {/* Main Settings Form Container */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 space-y-6">
        <AnimatePresence mode="wait">
          {/* SECTION 1: HERO & ANNOUNCEMENT */}
          {activeSection === 'hero' && (
            <motion.div
              key="settings-section-hero"
              initial={reduceMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={reduceMotion ? undefined : { opacity: 0, y: -6 }}
              transition={{ duration: reduceMotion ? 0 : 0.2, ease: [0.16, 1, 0.3, 1] }}
              className="space-y-4"
            >
            <div>
              <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                نام رسمی استاد
              </label>
              <input
                type="text"
                disabled
                value="حجت الاسلام دکتر زنجیرزن حسینی"
                className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-100 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-800 text-xs font-bold text-zinc-500 cursor-not-allowed"
              />
              <span className="text-[11px] text-zinc-400 mt-0.5 block">
                تثبیت‌شده طبق دستورالعمل‌های بنیادین معماری
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  عنوان اصلی هیرو (صفحه نخست)
                </label>
                <input
                  type="text"
                  value={formData.hero_title_fa || ''}
                  onChange={(e) => handleChange('hero_title_fa', e.target.value)}
                  placeholder="پایگاه تخصصی حکمت اسلامی و علوم عقلی"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] transition-colors"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  زیرعنوان هیرو
                </label>
                <input
                  type="text"
                  value={formData.hero_subtitle_fa || ''}
                  onChange={(e) => handleChange('hero_subtitle_fa', e.target.value)}
                  placeholder="تحت اشراف و تدریس حجت الاسلام دکتر زنجیرزن حسینی"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] transition-colors"
                />
              </div>
            </div>

            <div className="p-4 rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/40 space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <h4 className="text-xs font-bold text-zinc-800 dark:text-zinc-200">نوار اعلان سراسری بالای سایت</h4>
                  <p className="text-[11px] text-zinc-500 mt-0.5">نمایش پیام‌های مهم، تقویم ترم جدید یا ثبت‌نام کلاس‌ها در بالاترین بخش تمامی صفحات</p>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={Boolean(formData.announcement_bar_active)}
                  onClick={() => handleChange('announcement_bar_active', !formData.announcement_bar_active)}
                  className={`w-9 h-5 rounded-full transition-colors relative flex items-center p-0.5 cursor-pointer shrink-0 ${
                    formData.announcement_bar_active
                      ? 'bg-[#B85D36] dark:bg-[#E08A63]'
                      : 'bg-zinc-300 dark:bg-zinc-700'
                  }`}
                >
                  <span
                    className={`w-4 h-4 rounded-full bg-white shadow-xs transition-transform ${
                      formData.announcement_bar_active ? 'ltr:translate-x-4 rtl:-translate-x-4' : 'translate-x-0'
                    }`}
                  />
                </button>
              </div>

              <input
                type="text"
                value={formData.announcement_bar_text || ''}
                onChange={(e) => handleChange('announcement_bar_text', e.target.value)}
                placeholder="آغاز ثبت‌نام دوره جامع حکمت اشراق و اسفار اربعه — سال تحصیلی جدید"
                className="w-full px-3.5 py-2.5 rounded-xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] transition-colors"
              />

              {/* Visual Live Preview for Announcement Bar */}
              <div className="pt-2 border-t border-zinc-200 dark:border-zinc-800 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-bold text-zinc-600 dark:text-zinc-300 flex items-center gap-1.5">
                    <Eye className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
                    <span>پیش‌نمایش زنده نوار اعلان در بالای سایت:</span>
                  </span>
                  <a
                    href="/"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-[11px] text-[#B85D36] dark:text-[#E08A63] flex items-center gap-1 font-bold rounded-lg border border-transparent px-2 py-1 transition-colors duration-200 hover:border-[#B85D36]/40 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/40 dark:hover:bg-[#E08A63]/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35"
                  >
                    <span>مشاهده زنده روی سایت اصلی</span>
                    <ArrowUpRight className="w-3 h-3" />
                  </a>
                </div>

                <AnimatePresence mode="wait">
                  {formData.announcement_bar_active ? (
                    <motion.div
                      key="announcement-preview-on"
                      initial={reduceMotion ? false : { opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: 'auto' }}
                      exit={reduceMotion ? undefined : { opacity: 0, height: 0 }}
                      transition={{ duration: reduceMotion ? 0 : 0.2, ease: [0.16, 1, 0.3, 1] }}
                      className="overflow-hidden"
                    >
                      <div className="rounded-xl border border-[#B85D36]/30 dark:border-[#E08A63]/30 bg-white dark:bg-[#121316] p-3 text-xs flex items-center justify-between gap-3 shadow-xs">
                        <div className="flex items-center gap-2 min-w-0">
                          <span className="px-2 py-0.5 rounded-full bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] font-bold text-[10px] shrink-0">
                            اطلاعیه رسمی
                          </span>
                          <span className="truncate text-zinc-800 dark:text-zinc-200 font-medium font-dana">
                            {formData.announcement_bar_text || 'متن اطلاعیه رسمی در این بخش نمایش داده می‌شود...'}
                          </span>
                        </div>
                        <span className="px-3 py-1 rounded-lg bg-[#B85D36] dark:bg-[#E08A63] text-white text-[11px] font-bold shrink-0">
                          مشاهده دوره
                        </span>
                      </div>
                    </motion.div>
                  ) : (
                    <motion.div
                      key="announcement-preview-off"
                      initial={reduceMotion ? false : { opacity: 0 }}
                      animate={{ opacity: 1 }}
                      exit={reduceMotion ? undefined : { opacity: 0 }}
                      transition={{ duration: reduceMotion ? 0 : 0.16 }}
                      className="p-3 rounded-xl border border-dashed border-zinc-300 dark:border-zinc-800 text-center text-xs text-zinc-400"
                    >
                      نوار اعلان در حال حاضر خاموش است (روی سایت نمایش داده نمی‌شود).
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            </div>

            {/* Visual Live Preview for Hero Section */}
            <div className="p-4 rounded-2xl bg-zinc-100/70 dark:bg-[#0E0F12] border border-zinc-200 dark:border-zinc-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-zinc-600 dark:text-zinc-300 flex items-center gap-1.5">
                  <Eye className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
                  <span>پیش‌نمایش زنده بخش آغازین صفحه نخست:</span>
                </span>
                <span className="text-[10px] font-mono text-zinc-400">رندر بلادرنگ</span>
              </div>
              <div className="p-4 rounded-[16px] surface-card space-y-2">
                <div className="inline-block px-2.5 py-0.5 rounded-full bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] text-[11px] font-bold">
                  مرکز نشر رسمی آثار علمی حجت الاسلام دکتر زنجیرزن حسینی
                </div>
                <h3 className="text-sm sm:text-base font-bold text-zinc-900 dark:text-zinc-100 font-dana">
                  {formData.hero_title_fa || 'حجت الاسلام دکتر زنجیرزن حسینی'}
                </h3>
                <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed font-dana">
                  {formData.hero_subtitle_fa || 'درس‌گفتارها، شرح متون اصیل فلسفی و عرفانی، مقالات پژوهشی و پاسخ به پرسش‌های بنیادین'}
                </p>
              </div>
            </div>
            </motion.div>
          )}

          {/* SECTION 2: BIO & SRE STATS */}
          {activeSection === 'bio' && (
            <motion.div
              key="settings-section-bio"
              initial={reduceMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={reduceMotion ? undefined : { opacity: 0, y: -6 }}
              transition={{ duration: reduceMotion ? 0 : 0.2, ease: [0.16, 1, 0.3, 1] }}
              className="space-y-5"
            >
            {/* Academic Scholar Profile Card with Direct Photo Upload */}
            <div className="flex flex-col sm:flex-row items-center gap-5 p-5 rounded-2xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200 dark:border-zinc-800">
              <img
                src={formData.scholar_avatar || '/images/ostad_zanjirzan.jpg'}
                alt="حجت الاسلام دکتر زنجیرزن حسینی"
                className="w-24 h-24 rounded-2xl object-cover border-2 border-[#B85D36]/40 shadow-sm"
              />
              <div className="space-y-2 text-center sm:text-start flex-1">
                <h4 className="text-sm font-bold text-zinc-900 dark:text-white">
                  تصویر رسمی پروفایل استاد (حجت الاسلام دکتر زنجیرزن حسینی)
                </h4>
                <p className="text-xs text-zinc-500 dark:text-zinc-400">
                  این تصویر در کارت‌های معرفی، هیرو و شناسنامه علمی استاد در سراسر سامانه به صورت زنده نمایش داده می‌شود.
                </p>
                <label className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold cursor-pointer transition-all active:scale-95">
                  <span>{isUploadingAvatar ? 'در حال بارگذاری تصویر...' : 'انتخاب و آپلود عکس استاد از کامپیوتر'}</span>
                  <input
                    type="file"
                    accept="image/*"
                    onChange={handleAvatarUpload}
                    className="hidden"
                  />
                </label>
                {avatarUploadItem && (
                  <div className="pt-2">
                    <FileUploadProgress
                      items={[avatarUploadItem]}
                      compact
                      onRemove={() => setAvatarUploadItem(null)}
                    />
                  </div>
                )}
              </div>
            </div>

            <div>
              <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                شرح حال و زندگینامه علمی استاد (پاورقی و صفحه درباره استاد)
              </label>
              <textarea
                rows={4}
                value={formData.bio_fa || ''}
                onChange={(e) => handleChange('bio_fa', e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] resize-none leading-relaxed transition-colors"
              />
            </div>

            <div className="border-t border-zinc-200 dark:border-zinc-800 pt-4">
              <h4 className="text-xs font-bold text-zinc-800 dark:text-zinc-200 mb-3">آماره‌های علمی سامانه</h4>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div>
                  <label className="text-[11px] text-zinc-500 block mb-1">سابقه تدریس (سال)</label>
                  <input
                    type="text"
                    value={formData.stat_years || ''}
                    onChange={(e) => handleChange('stat_years', e.target.value)}
                    placeholder="۲۵+"
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] font-num"
                  />
                </div>
                <div>
                  <label className="text-[11px] text-zinc-500 block mb-1">جلسات صوتی ضبط‌شده</label>
                  <input
                    type="text"
                    value={formData.stat_sessions || ''}
                    onChange={(e) => handleChange('stat_sessions', e.target.value)}
                    placeholder="۱,۲۰۰+"
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] font-num"
                  />
                </div>
                <div>
                  <label className="text-[11px] text-zinc-500 block mb-1">آثار مکتوب و شروح</label>
                  <input
                    type="text"
                    value={formData.stat_books || ''}
                    onChange={(e) => handleChange('stat_books', e.target.value)}
                    placeholder="۱۴"
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] font-num"
                  />
                </div>
                <div>
                  <label className="text-[11px] text-zinc-500 block mb-1">دانشجویان فعال</label>
                  <input
                    type="text"
                    value={formData.stat_students || ''}
                    onChange={(e) => handleChange('stat_students', e.target.value)}
                    placeholder="۵,۰۰۰+"
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] font-num"
                  />
                </div>
              </div>
            </div>
            </motion.div>
          )}

          {/* SECTION 3: COMMUNICATIONS & SUPPORT */}
          {activeSection === 'links' && (
            <motion.div
              key="settings-section-links"
              initial={reduceMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={reduceMotion ? undefined : { opacity: 0, y: -6 }}
              transition={{ duration: reduceMotion ? 0 : 0.2, ease: [0.16, 1, 0.3, 1] }}
              className="space-y-4"
            >
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  پشتیبانی تلگرام
                </label>
                <input
                  type="text"
                  value={formData.telegram_support || ''}
                  onChange={(e) => handleChange('telegram_support', e.target.value)}
                  placeholder="https://t.me/Hekkmat7"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] font-mono"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  کانال تلگرام درس‌گفتارها
                </label>
                <input
                  type="text"
                  value={formData.telegram_channel || ''}
                  onChange={(e) => handleChange('telegram_channel', e.target.value)}
                  placeholder="https://t.me/AlNajmosageb313"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] font-mono"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  کانال ایتا
                </label>
                <input
                  type="text"
                  value={formData.eitaa_channel || ''}
                  onChange={(e) => handleChange('eitaa_channel', e.target.value)}
                  placeholder="https://eitaa.com/Hekkmat7"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] font-mono"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  اتاق پخش زنده اسکای‌روم (پیش‌فرض)
                </label>
                <input
                  type="text"
                  value={formData.skyroom_default_url || ''}
                  onChange={(e) => handleChange('skyroom_default_url', e.target.value)}
                  placeholder="https://www.skyroom.online/ch/zanjirzan/live"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] font-mono"
                />
              </div>
            </div>

            {/* Automated Class Reminder & SMS Schedule */}
            <div className="p-4 rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-zinc-50 dark:bg-zinc-900/40 space-y-3.5">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h4 className="text-xs font-bold text-zinc-800 dark:text-zinc-200 flex items-center gap-1.5">
                    <BellRing className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
                    <span>یادآوری خودکار جلسات آنلاین و پیامک</span>
                  </h4>
                  <p className="text-[11px] text-zinc-500 mt-0.5">
                    ارسال خودکار اعلان درون‌برنامه‌ای و پیامک یادآوری پیش از آغاز کلاس‌های برخط برای دانشجویان ثبت‌نام‌شده
                  </p>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={Boolean(formData.auto_class_reminder_enabled ?? true)}
                  onClick={() =>
                    handleChange('auto_class_reminder_enabled', !(formData.auto_class_reminder_enabled ?? true))
                  }
                  className={`w-9 h-5 rounded-full transition-colors relative flex items-center p-0.5 cursor-pointer shrink-0 ${
                    (formData.auto_class_reminder_enabled ?? true)
                      ? 'bg-[#B85D36] dark:bg-[#E08A63]'
                      : 'bg-zinc-300 dark:bg-zinc-700'
                  }`}
                >
                  <span
                    className={`w-4 h-4 rounded-full bg-white shadow-xs transition-transform ${
                      (formData.auto_class_reminder_enabled ?? true)
                        ? 'ltr:translate-x-4 rtl:-translate-x-4'
                        : 'translate-x-0'
                    }`}
                  />
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
                <div>
                  <label className="text-[11px] font-bold text-zinc-600 dark:text-zinc-300 block mb-1">
                    زمان ارسال خودکار پیش از کلاس
                  </label>
                  <ThemedSelect
                    value={String(formData.auto_class_reminder_lead_minutes ?? 120)}
                    onChange={(v) => handleChange('auto_class_reminder_lead_minutes', Number(v))}
                    options={[
                      { value: '30', label: '۳۰ دقیقه قبل از شروع جلسه' },
                      { value: '60', label: '۱ ساعت قبل از شروع جلسه' },
                      { value: '120', label: '۲ ساعت قبل از شروع جلسه (پیشنهادی)' },
                      { value: '1440', label: '۲۴ ساعت قبل (روز پیش از کلاس)' },
                    ]}
                  />
                </div>
                <div>
                  <label className="text-[11px] font-bold text-zinc-600 dark:text-zinc-300 block mb-1">
                    کانال ارسال خودکار
                  </label>
                  <ThemedSelect
                    value={String(formData.auto_class_reminder_channel ?? 'both')}
                    onChange={(v) => handleChange('auto_class_reminder_channel', v)}
                    options={[
                      { value: 'both', label: 'اعلان سامانه + پیامک (SMS)' },
                      { value: 'in_app', label: 'فقط اعلان داخل پنل دانشجو' },
                      { value: 'sms', label: 'فقط پیامک (SMS)' },
                    ]}
                  />
                </div>
              </div>
            </div>

            <div>
              <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                متن حق تألیف و پاورقی
              </label>
              <input
                type="text"
                value={formData.footer_copyright_fa || ''}
                onChange={(e) => handleChange('footer_copyright_fa', e.target.value)}
                placeholder="تمامی حقوق مادی و معنوی متعلق به پایگاه رسمی حجت الاسلام دکتر زنجیرزن حسینی است."
                className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
              />
            </div>
            </motion.div>
          )}

          {/* SECTION 3.5: CONTACT, TERMS, REFUND & ENAMAD */}
          {activeSection === 'legal' && (
            <motion.div
              key="settings-section-legal"
              initial={reduceMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={reduceMotion ? undefined : { opacity: 0, y: -6 }}
              transition={{ duration: reduceMotion ? 0 : 0.2, ease: [0.16, 1, 0.3, 1] }}
              className="space-y-4"
            >
              <p className="text-[11px] text-[#6E655F] dark:text-[#A89F96] leading-relaxed">
                این اطلاعات مستقیماً در صفحه‌های «تماس با ما» (`/contact`)، «قوانین و بازپرداخت» (`/terms`) و جایگاه اینماد در پاورقی نمایش داده می‌شود. تنها اطلاعات واقعی و تأییدشده را وارد کنید.
              </p>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                    نام کامل صاحب امتیاز / مسئول پاسخ‌گویی
                  </label>
                  <input
                    type="text"
                    value={formData.contact_owner_name || ''}
                    onChange={(e) => handleChange('contact_owner_name', e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
                <div>
                  <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                    تلفن ثابت پاسخ‌گو
                  </label>
                  <input
                    type="text"
                    dir="ltr"
                    value={formData.contact_phone || ''}
                    onChange={(e) => handleChange('contact_phone', e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs font-num outline-none focus:border-[#B85D36]"
                  />
                </div>
                <div>
                  <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                    ساعت پاسخ‌گویی پشتیبانی
                  </label>
                  <input
                    type="text"
                    value={formData.contact_hours || ''}
                    onChange={(e) => handleChange('contact_hours', e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
                <div>
                  <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                    ایمیل رسمی
                  </label>
                  <input
                    type="email"
                    dir="ltr"
                    value={formData.contact_email || ''}
                    onChange={(e) => handleChange('contact_email', e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs font-mono outline-none focus:border-[#B85D36]"
                  />
                </div>
                <div>
                  <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                    کد پستی ۱۰ رقمی
                  </label>
                  <input
                    type="text"
                    dir="ltr"
                    maxLength={10}
                    value={formData.contact_postal_code || ''}
                    onChange={(e) => handleChange('contact_postal_code', e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs font-num outline-none focus:border-[#B85D36]"
                  />
                </div>
                <div>
                  <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                    کد پیگیری اینماد (اختیاری)
                  </label>
                  <input
                    type="text"
                    dir="ltr"
                    value={formData.enamad_code || ''}
                    onChange={(e) => handleChange('enamad_code', e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs font-mono outline-none focus:border-[#B85D36]"
                  />
                </div>
              </div>

              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  نشانی کامل پستی
                </label>
                <textarea
                  rows={2}
                  value={formData.contact_address || ''}
                  onChange={(e) => handleChange('contact_address', e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] resize-none"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  نشانی تأیید رسمی اینماد (فقط با https://trustseal.enamad.ir/)
                </label>
                <input
                  type="url"
                  dir="ltr"
                  value={formData.enamad_verify_url || ''}
                  onChange={(e) => handleChange('enamad_verify_url', e.target.value)}
                  placeholder="https://trustseal.enamad.ir/?id=...&Code=..."
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs font-mono outline-none focus:border-[#B85D36]"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  متن قوانین و مقررات استفاده
                </label>
                <textarea
                  rows={5}
                  value={formData.terms_text_fa || ''}
                  onChange={(e) => handleChange('terms_text_fa', e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] leading-relaxed"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  متن شرایط انصراف و بازپرداخت وجه
                </label>
                <textarea
                  rows={5}
                  value={formData.refund_policy_fa || ''}
                  onChange={(e) => handleChange('refund_policy_fa', e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] leading-relaxed"
                />
              </div>
            </motion.div>
          )}

          {/* SECTION 4: AI ASSISTANT & RAG */}
          {activeSection === 'ai' && (
            <motion.div
              key="settings-section-ai"
              initial={reduceMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={reduceMotion ? undefined : { opacity: 0, y: -6 }}
              transition={{ duration: reduceMotion ? 0 : 0.2, ease: [0.16, 1, 0.3, 1] }}
              className="space-y-4"
            >
            {!Boolean(siteConfig?.ai_enabled) && (
              <div className="p-4 rounded-2xl bg-[#FBF0EB] dark:bg-[#2A221E] border border-[#B85D36]/25 text-xs text-[#7C3E22] dark:text-[#E5B8A1] leading-relaxed">
                {dict.ai_coming_soon_admin_notice}
              </div>
            )}
            <div>
              <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                پیام آغازین دستیار هوشمند علمی
              </label>
              <textarea
                rows={3}
                value={formData.ai_welcome_message || ''}
                onChange={(e) => handleChange('ai_welcome_message', e.target.value)}
                placeholder="سلام! من دستیار هوشمند علمی پایگاه حجت الاسلام دکتر زنجیرزن حسینی هستم..."
                className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] resize-none leading-relaxed transition-colors"
              />
            </div>

            <div className="p-4 rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/40 flex items-center justify-between">
              <div>
                <h4 className="text-xs font-bold text-zinc-800 dark:text-zinc-200 flex items-center gap-1.5">
                  <Shield className="w-3.5 h-3.5 text-emerald-600" />
                  <span>پاسخ‌گویی انحصاری بر اساس متون و دروس استاد</span>
                </h4>
                <p className="text-[11px] text-zinc-500 mt-0.5">
                  در صورت فعال بودن، مدل هوش مصنوعی تنها به متون معتبر تدریس‌های استاد استناد می‌کند و از حدس‌های متفرقه امتناع می‌ورزد.
                </p>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={Boolean(formData.strict_corpus_only)}
                onClick={() => handleChange('strict_corpus_only', !formData.strict_corpus_only)}
                className={`w-9 h-5 rounded-full transition-colors relative flex items-center p-0.5 cursor-pointer shrink-0 ${
                  formData.strict_corpus_only
                    ? 'bg-[#B85D36] dark:bg-[#E08A63]'
                    : 'bg-zinc-300 dark:bg-zinc-700'
                }`}
              >
                <span
                  className={`w-4 h-4 rounded-full bg-white shadow-xs transition-transform ${
                    formData.strict_corpus_only ? 'ltr:translate-x-4 rtl:-translate-x-4' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>

            <div>
              <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                پرسش‌های پیشنهادی سریع (هر خط یک پرسش)
              </label>
              <textarea
                rows={4}
                value={
                  Array.isArray(formData.suggested_questions)
                    ? formData.suggested_questions.join('\n')
                    : formData.suggested_questions || ''
                }
                onChange={(e) =>
                  handleChange(
                    'suggested_questions',
                    e.target.value.split('\n').filter((q) => q.trim().length > 0)
                  )
                }
                placeholder="اصالت وجود در حکمت متعالیه چیست؟&#10;سلسله مراتب انوار در حکمت اشراق&#10;برهان صدیقین در اثبات واجب تعالی"
                className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] font-mono leading-relaxed transition-colors"
              />
            </div>
            </motion.div>
          )}
        </AnimatePresence>

        <div className="flex justify-end pt-4 border-t border-zinc-200 dark:border-zinc-800">
          <button
            type="button"
            onClick={handleSave}
            disabled={isSaving}
            className="px-6 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold shadow-xs transition active:scale-95 flex items-center gap-2 cursor-pointer disabled:opacity-50"
          >
            <CheckCircle2 className="w-4 h-4" />
            <span>{isSaving ? 'در حال اعمال تغییرات...' : 'ثبت نهایی و انتشار بر روی پایگاه'}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
