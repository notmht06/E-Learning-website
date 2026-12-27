'use client';

import React, { useState, useEffect } from 'react';
import {
  TrendingUp,
  Headphones,
  ShoppingBag,
  Radio,
} from 'lucide-react';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { apiClient } from '@/services/apiClient';
import { AdminKPIAnalytics } from '@/types';
import { KpiMetricStrip, KpiMetricItem } from '@/components/dashboard/shared/KpiMetricStrip';
import { MinimalistBarChart, BarChartDataPoint } from '@/components/dashboard/shared/MinimalistBarChart';

function formatCompactTomans(value: number, toLocale: (v: string | number) => string): string {
  if (!value || value <= 0) return toLocale(0);
  if (value >= 1_000_000) return `${toLocale((value / 1_000_000).toFixed(1))}m`;
  if (value >= 1_000) return `${toLocale(Math.round(value / 1_000))}k`;
  return toLocale(value);
}

export function AdminStatsTab() {
  const { auditLogs } = useData();
  const { toLocale, dict } = useLanguage();
  const [activeRange, setActiveRange] = useState<string>('30days');
  const [analytics, setAnalytics] = useState<AdminKPIAnalytics | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [loadError, setLoadError] = useState<boolean>(false);

  useEffect(() => {
    let active = true;
    setIsLoading(true);
    setLoadError(false);
    apiClient.admin
      .getAnalytics()
      .then((res) => {
        if (active) setAnalytics(res);
      })
      .catch((err) => {
        console.error('Failed to load admin analytics:', err);
        if (active) setLoadError(true);
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const totalRevenueVal = analytics?.total_revenue_value ?? 0;
  const totalCoursesVal = analytics?.total_courses_count ?? 0;
  const totalOrdersVal = analytics?.total_orders_count ?? 0;
  const activeSessionsVal = analytics?.active_sessions_count ?? 0;
  const growthLabel = analytics?.monthly_sales_growth || dict.stats_no_data;

  const metrics: KpiMetricItem[] = [
    {
      id: 'revenue',
      serial: '[ ۰۱ ]',
      title: dict.admin_kpi_revenue_title,
      value: `${toLocale(analytics?.total_revenue_tomans ?? '۰')} ${dict.admin_unit_toman}`,
      numericValue: totalRevenueVal,
      unit: dict.admin_unit_toman,
      sublabel: `${dict.stats_growth_label}: ${growthLabel === 'بدون داده' ? dict.stats_no_data : toLocale(growthLabel)}`,
      icon: TrendingUp,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
    {
      id: 'courses',
      serial: '[ ۰۲ ]',
      title: dict.admin_kpi_courses_title,
      value: `${toLocale(totalCoursesVal)} ${dict.admin_unit_courses}`,
      numericValue: totalCoursesVal,
      unit: dict.admin_unit_courses,
      sublabel: dict.admin_kpi_courses_sub,
      icon: Headphones,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
    {
      id: 'orders',
      serial: '[ ۰۳ ]',
      title: dict.admin_kpi_orders_title,
      value: `${toLocale(totalOrdersVal)} ${dict.admin_unit_orders}`,
      numericValue: totalOrdersVal,
      unit: dict.admin_unit_orders,
      sublabel: dict.admin_kpi_orders_sub,
      icon: ShoppingBag,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
    {
      id: 'drm',
      serial: '[ ۰۴ ]',
      title: dict.admin_kpi_drm_title,
      value: `${toLocale(activeSessionsVal)} ${dict.admin_unit_licenses}`,
      numericValue: activeSessionsVal,
      unit: dict.admin_unit_licenses,
      sublabel: dict.admin_kpi_drm_sub,
      icon: Radio,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
  ];

  const chartDataByRange: Record<string, BarChartDataPoint[]> = {
    '7days': (analytics?.revenue_7days || []).map((pt) => ({
      id: pt.id,
      label: pt.label,
      value: pt.value,
      formattedValue: formatCompactTomans(pt.value, toLocale),
    })),
    '30days': (analytics?.revenue_30days || []).map((pt) => ({
      id: pt.id,
      label: pt.label,
      value: pt.value,
      formattedValue: formatCompactTomans(pt.value, toLocale),
    })),
  };

  const timeRanges = [
    { id: '7days', label: dict.admin_range_7days },
    { id: '30days', label: dict.admin_range_30days },
  ];

  const activeData = chartDataByRange[activeRange] || [];

  return (
    <div className="space-y-6 text-start">
      {isLoading && (
        <div className="text-xs text-zinc-500">{dict.stats_loading}</div>
      )}
      {loadError && (
        <div className="p-3 rounded-xl border border-red-500/30 bg-red-500/10 text-xs text-red-700 dark:text-red-400">
          {dict.stats_error}
        </div>
      )}

      <KpiMetricStrip metrics={metrics} />

      <MinimalistBarChart
        title={dict.admin_chart_title}
        subtitle={dict.admin_chart_subtitle}
        data={activeData}
        timeRanges={timeRanges}
        activeTimeRange={activeRange}
        onTimeRangeChange={setActiveRange}
        metricUnit={dict.admin_unit_toman}
      />

      {/* System Audit Logs */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-[15px] font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
              {dict.admin_audit_title}
            </h2>
          </div>
          <span className="text-[11px] font-num tabular-nums text-[#8C827A] dark:text-[#A89F96]">
            {dict.admin_audit_total}: {toLocale(auditLogs.length)}
          </span>
        </div>

        {auditLogs.length === 0 ? (
          <p className="text-xs text-zinc-500 py-4 text-center">{dict.stats_empty_audit}</p>
        ) : (
          <>
            <div className="space-y-2.5 md:hidden">
              {auditLogs.slice(0, 8).map((log) => (
                <div
                  key={`card-${log.id}`}
                  className="rounded-xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5]/70 dark:bg-[#141210]/70 p-3 text-xs space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-zinc-900 dark:text-zinc-100">{log.action}</span>
                    <span className="font-mono text-[11px] text-zinc-400">{log.id}</span>
                  </div>
                  <p className="text-[11px] text-zinc-500 line-clamp-2">{log.details}</p>
                  <div className="flex items-center justify-between text-[11px] text-zinc-400 pt-1">
                    <span>{log.user}</span>
                    <span className="font-num">{log.timestamp}</span>
                  </div>
                </div>
              ))}
            </div>

            <div className="hidden md:block overflow-x-auto">
              <table className="w-full min-w-[640px] text-xs text-start">
                <thead>
                  <tr className="border-b border-[#E6DFD5]/80 dark:border-[#2A2622] text-[#6E655F] dark:text-[#A89F96]">
                    <th scope="col" className="py-3 pe-4 font-medium text-start whitespace-nowrap">{dict.th_id}</th>
                    <th scope="col" className="py-3 px-4 font-medium text-start whitespace-nowrap">{dict.th_action}</th>
                    <th scope="col" className="py-3 px-4 font-medium text-start whitespace-nowrap">{dict.th_user}</th>
                    <th scope="col" className="py-3 px-4 font-medium text-start min-w-[200px]">{dict.th_details}</th>
                    <th scope="col" className="py-3 ps-4 font-medium text-start whitespace-nowrap">{dict.th_time}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
                  {auditLogs.slice(0, 8).map((log) => (
                    <tr key={log.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40 transition">
                      <td className="py-3 pe-4 font-mono text-zinc-400 whitespace-nowrap">{log.id}</td>
                      <td className="py-3 px-4 font-medium text-zinc-800 dark:text-zinc-200 whitespace-nowrap">{log.action}</td>
                      <td className="py-3 px-4 text-zinc-600 dark:text-zinc-400 whitespace-nowrap">{log.user}</td>
                      <td className="py-3 px-4 text-zinc-600 dark:text-zinc-400 min-w-[200px]">{log.details}</td>
                      <td className="py-3 ps-4 text-zinc-400 font-num whitespace-nowrap">{log.timestamp}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
