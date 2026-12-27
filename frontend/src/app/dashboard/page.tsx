'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { motion, useReducedMotion } from 'motion/react';
import {
  Compass,
  Headphones,
  BookMarked,
  Package,
  Award,
  ShieldCheck,
  Sparkles,
  UserCog,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { useLanguage } from '@/context/LanguageContext';
import { ShellLayout } from '@/components/shell/ShellLayout';
import { ShellAuthGate } from '@/components/shell/ShellAuthGate';
import { ShellNavItem } from '@/components/shell/ShellSidebar';
import {
  DashboardOverviewTab,
  DashboardCoursesTab,
  DashboardNotesTab,
  DashboardOrdersTab,
  DashboardCertificatesTab,
  DashboardSecurityTab,
  DashboardSettingsTab,
} from '@/components/dashboard/tabs';
import { CourseScopedAITutor } from '@/components/learn/CourseScopedAITutor';
import { useData } from '@/context/DataContext';

export type DashboardTab =
  | 'overview'
  | 'courses'
  | 'ai'
  | 'notes'
  | 'orders'
  | 'certificates'
  | 'security'
  | 'settings';

const tabLocalization: Record<'fa' | 'ar' | 'en', Record<DashboardTab, string>> = {
  fa: {
    overview: 'پیشخوان پژوهشی دانشجو',
    courses: 'درس‌گفتارهای ثبت‌نام‌شده من',
    ai: 'دستیار هوشمند درس',
    notes: 'دفتر یادداشت و حاشیه‌نگاری دروس',
    orders: 'فاکتورها و سوابق ثبت‌نام دوره‌ها',
    certificates: 'گواهی‌نامه‌های رسمی پایان دوره',
    security: 'امنیت حساب و دستگاه‌های متصل (DRM)',
    settings: 'تنظیمات مشخصات فردی و صدور مدرک',
  },
  ar: {
    overview: 'لوحة الباحث العلمي',
    courses: 'دوراتي ومحاضراتي المسجلة',
    ai: 'المساعد العلمي للدورات (AI)',
    notes: 'دفتر الملاحظات والحواشي الدراسية',
    orders: 'فواتير وسجلات التسجيل في الدورات',
    certificates: 'شهادات إتمام الدورات الرسمية',
    security: 'الأمان وإدارة الأجهزة المتصلة',
    settings: 'إعدادات الحساب وإصدار الشهادة',
  },
  en: {
    overview: 'Student Scholarly Dashboard',
    courses: 'My Registered Lectures',
    ai: 'AI Scholarly Tutor',
    notes: 'Study Notes & Margin Commentary',
    orders: 'Enrollment Records & Invoices',
    certificates: 'Official Academic Certificates',
    security: 'Account Security & Active Devices',
    settings: 'Account Settings & Certificate Profile',
  },
};

const navLabels: Record<'fa' | 'ar' | 'en', Record<DashboardTab, string>> = {
  fa: {
    overview: 'پیشخوان پژوهشی',
    courses: 'دوره‌های من',
    ai: 'دستیار هوشمند',
    notes: 'دفتر یادداشت',
    orders: 'فاکتورها و ثبت‌نام',
    certificates: 'گواهی‌نامه‌ها',
    security: 'امنیت و نشست‌ها',
    settings: 'تنظیمات و مدرک',
  },
  ar: {
    overview: 'لوحة الباحث',
    courses: 'دوراتي',
    ai: 'المساعد الذكي (AI)',
    notes: 'دفتر الملاحظات',
    orders: 'سجلات التسجيل',
    certificates: 'الشهادات',
    security: 'الأجهزة المتصلة',
    settings: 'الإعدادات',
  },
  en: {
    overview: 'Research Workspace',
    courses: 'My Lectures',
    ai: 'AI Course Tutor',
    notes: 'Notes & Margins',
    orders: 'Invoices',
    certificates: 'Certificates',
    security: 'Active Devices',
    settings: 'Settings & Profile',
  },
};

export default function UserDashboardPage() {
  const router = useRouter();
  const { user, isLoading, logout } = useAuth();
  const { currentLang, t, dict, localizeHref } = useLanguage();
  const { siteConfig } = useData();
  const aiEnabled = Boolean(siteConfig?.ai_enabled);

  const [activeTab, setActiveTab] = useState<DashboardTab>('overview');
  const reduceMotion = useReducedMotion() ?? false;

  React.useEffect(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const tabParam = params.get('tab') as DashboardTab | null;
      const validTabs: DashboardTab[] = [
        'overview',
        'courses',
        'ai',
        'notes',
        'orders',
        'certificates',
        'security',
        'settings',
      ];
      if (tabParam && validTabs.includes(tabParam)) {
        setActiveTab(tabParam);
      }
    }
  }, []);

  const langKey = currentLang === 'ar' || currentLang === 'en' ? currentLang : 'fa';
  const titles = tabLocalization[langKey];
  const labels = navLabels[langKey];

  React.useEffect(() => {
    if (!isLoading && !user) {
      router.push(localizeHref('/login?redirect=/dashboard'));
    }
  }, [user, isLoading, router, localizeHref]);

  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#F7F4EF] dark:bg-[#1F1A17] flex items-center justify-center">
        <div className="w-8 h-8 rounded-full border-2 border-[#B85D36] border-t-transparent animate-spin" />
      </div>
    );
  }

  if (!user) {
    return (
      <ShellAuthGate
        portalType="student"
        onLogin={() => router.push(localizeHref('/login?redirect=/dashboard'))}
      />
    );
  }

  const navItems: ShellNavItem[] = [
    { id: 'overview', label: t('dash_tab_overview', labels.overview), icon: Compass },
    { id: 'courses', label: t('dash_tab_courses', labels.courses), icon: Headphones },
    { id: 'ai', label: aiEnabled ? t('dash_tab_ai', labels.ai) : `${t('dash_tab_ai', labels.ai)} (${dict.ai_coming_soon_badge})`, icon: Sparkles },
    { id: 'notes', label: t('dash_tab_notes', labels.notes), icon: BookMarked },
    { id: 'orders', label: t('dash_tab_orders', labels.orders), icon: Package },
    { id: 'certificates', label: t('dash_tab_certificates', labels.certificates), icon: Award },
    { id: 'security', label: t('dash_tab_security', labels.security), icon: ShieldCheck },
    { id: 'settings', label: t('dash_tab_settings', labels.settings), icon: UserCog },
  ];

  const portalBadge =
    dict.ui_student_portal;

  const portalTitle =
    dict.ui_student_scholarly_console;

  const firstEnrolledCourse = user.enrolledCourseIds?.[0] || '';

  return (
    <ShellLayout
      portalType="student"
      portalBadge={portalBadge}
      portalTitle={portalTitle}
      navItems={navItems}
      activeTab={activeTab}
      onTabChange={(tabId) => setActiveTab(tabId as DashboardTab)}
      headerTitle={titles[activeTab]}
      userName={user.name}
      userRole={dict.ui_student}
      userAvatar={user.avatar || user.avatar_url}
      onLogout={logout}
    >
      <motion.div
        key={activeTab}
        initial={reduceMotion ? false : { opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
      >
        {activeTab === 'overview' && <DashboardOverviewTab />}
        {activeTab === 'courses' && <DashboardCoursesTab />}
        {activeTab === 'ai' && (
          <CourseScopedAITutor
            courseId={firstEnrolledCourse}
            courseTitle={dict.ai_tutor_enrolled_courses_title}
            subject="همه"
          />
        )}
        {activeTab === 'notes' && <DashboardNotesTab />}
        {activeTab === 'orders' && <DashboardOrdersTab />}
        {activeTab === 'certificates' && <DashboardCertificatesTab />}
        {activeTab === 'security' && <DashboardSecurityTab />}
        {activeTab === 'settings' && <DashboardSettingsTab />}
      </motion.div>
    </ShellLayout>
  );
}
