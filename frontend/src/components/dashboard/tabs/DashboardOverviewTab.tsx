'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  Headphones,
  TrendingUp,
  BookMarked,
  Award,
  Play,
  Sparkles,
  GraduationCap,
  Clock,
  Radio,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { KpiMetricStrip, KpiMetricItem } from '@/components/dashboard/shared/KpiMetricStrip';
import { MinimalistBarChart } from '@/components/dashboard/shared/MinimalistBarChart';
import { OngoingCoursesTable, OngoingCourseItem } from '@/components/dashboard/OngoingCoursesTable';
import { OnlineClassesCalendarCard } from '@/components/dashboard/OnlineClassesCalendarCard';
import { LiveClassCountdownCard } from '@/components/dashboard/shared/LiveClassCountdownCard';
import { overviewText } from './DashboardOverviewConfig';
import { apiClient } from '@/services/apiClient';
import { StudentOverview } from '@/types';
import { BarChartDataPoint } from '@/components/dashboard/shared/MinimalistBarChart';
import { SCHOLAR_NAME } from '@/lib/constants';
import { toPersianDigits } from '@/lib/jalali';

function isCourseEnrolled(courseId: string, enrolledIds: string[]): boolean {
  if (enrolledIds.includes(courseId)) return true;
  if (courseId === 'course-mantiq-mabadi' && (enrolledIds.includes('course1') || enrolledIds.includes('course-mabadi-mantiq'))) return true;
  if (courseId === 'course-falsafe-bidayah' && (enrolledIds.includes('course2') || enrolledIds.includes('course-bidayat'))) return true;
  if (courseId === 'course-falsafe-asfar-1' && (enrolledIds.includes('course3') || enrolledIds.includes('course-asfar'))) return true;
  return false;
}

export function DashboardOverviewTab() {
  const { user } = useAuth();
  const { courses, orders } = useData();
  const { dict, currentLang, toLocale, t, localizeHref } = useLanguage();
  const langKey = (currentLang === 'ar' || currentLang === 'en') ? currentLang : 'fa';
  const text = overviewText[langKey];

  const [activeRange, setActiveRange] = useState<string>('7days');
  const [overview, setOverview] = useState<StudentOverview | null>(null);

  useEffect(() => {
    let active = true;
    apiClient.auth
      .getOverview()
      .then((res) => {
        if (active) setOverview(res);
      })
      .catch((err) => {
        console.error('Failed to load student overview:', err);
      });
    return () => {
      active = false;
    };
  }, []);

  const enrolledCourseIds = user?.enrolledCourseIds || [];
  const allCourses = Object.values(courses);
  const enrolledCourses = allCourses.filter((c) => isCourseEnrolled(c.id, enrolledCourseIds));
  const firstCourse = enrolledCourses[0] || null;

  const progressMap = new Map((overview?.courses_progress || []).map((item) => [item.course_id, item]));
  const overallProgress = overview?.overall_progress_percent ?? 0;
  const notesCount = overview?.notes_count ?? 0;
  const paidOrdersCount = overview?.paid_orders_count ?? 0;
  const firstCourseProgress = firstCourse ? (progressMap.get(firstCourse.id)?.progress_percent ?? 0) : 0;

  // 1. KPI Metric Strip Items (strictly from database)
  const metrics: KpiMetricItem[] = [
    {
      id: 'active_courses',
      serial: '[ ۰۱ ]',
      title: t('kpi_active_courses', text.kpi_courses_title),
      value: `${toLocale(overview?.enrolled_courses_count ?? enrolledCourses.length)} ${currentLang === 'en' ? 'Courses' : 'دوره'}`,
      numericValue: overview?.enrolled_courses_count ?? enrolledCourses.length,
      unit: currentLang === 'en' ? 'Courses' : 'دوره',
      sublabel: text.kpi_courses_sub,
      icon: Headphones,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
    {
      id: 'study_progress',
      serial: '[ ۰۲ ]',
      title: t('kpi_study_progress', text.kpi_progress_title),
      value: `${toLocale(overallProgress)}٪`,
      numericValue: overallProgress,
      unit: '٪',
      sublabel: text.kpi_progress_sub,
      icon: TrendingUp,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
    {
      id: 'notes_count',
      serial: '[ ۰۳ ]',
      title: t('kpi_notes_count', text.kpi_notes_title),
      value: `${toLocale(notesCount)} ${currentLang === 'en' ? 'Notes' : 'یادداشت'}`,
      numericValue: notesCount,
      unit: currentLang === 'en' ? 'Notes' : 'یادداشت',
      sublabel: text.kpi_notes_sub,
      icon: BookMarked,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
    {
      id: 'orders_count',
      serial: '[ ۰۴ ]',
      title: t('kpi_orders_count', text.kpi_orders_title),
      value: `${toLocale(paidOrdersCount)} ${currentLang === 'en' ? 'Invoices' : 'فاکتور'}`,
      numericValue: paidOrdersCount,
      unit: currentLang === 'en' ? 'Invoices' : 'فاکتور',
      sublabel: text.kpi_orders_sub,
      icon: Award,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
  ];

  // 2. Real Chart Dataset & Ranges (zero when no activity recorded)
  const chartDataByRange: Record<string, BarChartDataPoint[]> = {
    today: (overview?.activity_today || []).map((pt) => ({
      id: pt.id,
      label: toLocale(pt.label),
      value: pt.value,
      formattedValue: `${toLocale(pt.value)} ${dict.stats_unit_minute}`,
    })),
    '7days': (overview?.activity_7days || []).map((pt) => ({
      id: pt.id,
      label: pt.label,
      value: pt.value,
      formattedValue: `${toLocale(pt.value)} ${text.unit_hours}`,
    })),
    '30days': (overview?.activity_30days || []).map((pt) => ({
      id: pt.id,
      label: toLocale(pt.label),
      value: pt.value,
      formattedValue: `${toLocale(pt.value)} ${text.unit_hours}`,
    })),
  };
  const timeRanges = [
    { id: 'today', label: t('chart_today', text.range_today) },
    { id: '7days', label: t('chart_7days', text.range_7days) },
    { id: '30days', label: t('chart_30days', text.range_30days) },
  ];

  // 3. Ongoing Courses Mapped from Real DB Progress
  const ongoingCourses: OngoingCourseItem[] = enrolledCourses.map((c) => {
    const dbProg = progressMap.get(c.id);
    const chaptersCount = dbProg?.total_chapters ?? (c.chapters?.length || 0);
    const completed = dbProg?.completed_chapters ?? 0;
    const progress = dbProg?.progress_percent ?? 0;

    const title = currentLang === 'en' && c.title_en ? c.title_en : (currentLang === 'ar' && c.title_ar ? c.title_ar : c.title_fa);
    const subject = dict.ui_rational_sciences;
    const currentChapter: string = dbProg?.last_chapter_title || dict.stats_no_session_yet;

    return {
      id: c.id,
      title,
      subject,
      instructor: SCHOLAR_NAME,
      currentChapterTitle: currentChapter,
      completedChapters: completed,
      totalChapters: chaptersCount,
      progressPercent: progress,
      courseType: (c.course_type as 'offline' | 'online') || 'offline',
    };
  });

  const studentName = user?.name || user?.full_name || 'دانشجوی گرامی';

  return (
    <div className="space-y-6 text-start">
      {/* 1. Academic Personalized Welcome Header */}
      <div className="p-6 rounded-[20px] surface-card relative overflow-hidden">
        <div className="relative z-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <span className="px-3 py-0.5 rounded-full text-xs font-bold bg-[#FBF0EB] text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63]">
                میز کار پژوهشی دانشجو
              </span>
              <span className="text-xs text-[#6E655F]">•</span>
              <span className="text-[13px] text-[#6E655F] dark:text-[#A89F96] font-num">
                {toPersianDigits(enrolledCourses.length)} دوره فعال
              </span>
            </div>
            <h1 className="text-lg sm:text-xl font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
              سلام، {studentName}؛ به پیشخوان درسی خوش آمدید
            </h1>
            <p className="text-[13px] text-[#6E655F] dark:text-[#A89F96] max-w-2xl">
              سلسله مباحث و دروس خارج حکمت، کلام و علوم عقلی تحت اشراف علمی {SCHOLAR_NAME}.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Link
              href={localizeHref('/courses')}
              className="px-4 py-2.5 rounded-xl bg-[#FBF0EB] hover:bg-[#F5E2D8] dark:bg-[#211E1B] text-[13px] font-bold text-[#B85D36] dark:text-[#E08A63] transition active:scale-[0.97] cursor-pointer"
            >
              کاتالوگ دوره‌ها
            </Link>
          </div>
        </div>
      </div>

      {/* 2. Live Upcoming Class Countdown Banner */}
      <LiveClassCountdownCard enrolledCourses={enrolledCourses} />

      {/* 3. Hero Quick-Resume Player Card */}
      {firstCourse && (
        <div className="surface-card-interactive rounded-[20px] p-5 sm:p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="space-y-2 flex-1">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-[#B85D36] dark:bg-[#E08A63]" />
              <span className="text-xs text-[#B85D36] dark:text-[#E08A63] font-bold block">
                {text.continue_session}
              </span>
            </div>
            <h2 className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
              {currentLang === 'en' && firstCourse.title_en
                ? firstCourse.title_en
                : currentLang === 'ar' && firstCourse.title_ar
                ? firstCourse.title_ar
                : firstCourse.title_fa}
            </h2>
            <div className="flex items-center gap-3 text-[13px] text-[#6E655F] dark:text-[#A89F96]">
              <span>{text.scholar_line}</span>
              <span>•</span>
              <span className="font-num">{dict.stats_overall_progress}: {toLocale(firstCourseProgress)}٪</span>
            </div>
            {/* Visual mini progress track */}
            <div className="w-full max-w-md h-2 rounded-full bg-[#EFECE5] dark:bg-[#211E1B] overflow-hidden">
              <div className="h-full bg-[#B85D36] dark:bg-[#E08A63] rounded-full transition-all duration-500" style={{ width: `${firstCourseProgress}%` }} />
            </div>
          </div>

          <Link
            href={localizeHref(`/courses/${firstCourse.id}/learn`)}
            className="px-5 py-3 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-[13px] font-bold shadow-xs transition flex items-center gap-2 cursor-pointer shrink-0 active:scale-[0.97]"
          >
            <Play className="w-4 h-4 fill-current translate-x-0.5" />
            <span>{text.resume_btn}</span>
          </Link>
        </div>
      )}

      {/* 3. Online Classes Calendar & Upcoming Live Sessions */}
      <OnlineClassesCalendarCard enrolledCourses={enrolledCourses} />

      {/* 4. KPI Metric Strip */}
      <KpiMetricStrip metrics={metrics} />

      {/* 5. Minimalist Weekly Study Activity Chart */}
      <MinimalistBarChart
        title={t('chart_study_activity', text.chart_title)}
        subtitle={text.chart_sub}
        data={chartDataByRange[activeRange] || chartDataByRange['7days']}
        timeRanges={timeRanges}
        activeTimeRange={activeRange}
        onTimeRangeChange={setActiveRange}
        metricUnit={text.unit_hours}
      />

      {/* 6. Ongoing Courses Table & Lesson Stepper */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
            فهرست دوره‌های ثبت‌نام‌شده و سیر پیشرفت
          </h3>
          <span className="text-xs font-num text-zinc-500">
            {toPersianDigits(ongoingCourses.length)} دوره در حال مطالعه
          </span>
        </div>
        <OngoingCoursesTable courses={ongoingCourses} />
      </div>
    </div>
  );
}
