'use client';

import React, { useState, useEffect } from 'react';
import {
  TrendingUp,
  Headphones,
  ShoppingBag,
  Radio,
  Sparkles,
  ThumbsUp,
  ThumbsDown,
  GitBranch,
} from 'lucide-react';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { apiClient } from '@/services/apiClient';
import { KpiMetricStrip, KpiMetricItem } from '@/components/dashboard/shared/KpiMetricStrip';
import { MinimalistBarChart, BarChartDataPoint } from '@/components/dashboard/shared/MinimalistBarChart';

export function AdminStatsTab() {
  const { courses, books, orders, drmSessions, auditLogs } = useData();
  const { toLocale, dict } = useLanguage();
  const [activeRange, setActiveRange] = useState<string>('30days');
  const [aiObs, setAiObs] = useState<{
    total_threads: number;
    total_messages: number;
    positive_feedback_count: number;
    negative_feedback_count: number;
    langfuse_configured: boolean;
    langsmith_configured: boolean;
    active_llm_providers: string[];
    stt_chain: string[];
    recent_items: Array<{
      id: string;
      thread_id: string;
      course_id?: string | null;
      question: string;
      reply: string;
      feedback?: 'up' | 'down' | null;
      mode: string;
      agent_trace: Array<{ node?: string; status?: string; detail?: string }>;
      created_at?: string | null;
    }>;
  } | null>(null);

  useEffect(() => {
    let mounted = true;
    apiClient.ai
      .getAdminObservability()
      .then((data) => {
        if (mounted) setAiObs(data);
      })
      .catch((err) => {
        console.warn('Failed to load AI observability:', err);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const totalRevenue = orders.reduce((sum, ord) => {
    const raw = ord.total.replace(/[^0-9]/g, '');
    return sum + (Number(raw) || 0);
  }, 0);

  const activeDrmCount = drmSessions.filter((s) => s.status === 'فعال').length;

  const metrics: KpiMetricItem[] = [
    {
      id: 'revenue',
      serial: '[ ۰۱ ]',
      title: dict.admin_kpi_revenue_title,
      value: `${toLocale(totalRevenue.toLocaleString())} ${dict.admin_unit_toman}`,
      numericValue: totalRevenue,
      unit: dict.admin_unit_toman,
      sublabel: dict.admin_kpi_revenue_sub,
      icon: TrendingUp,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
    {
      id: 'courses',
      serial: '[ ۰۲ ]',
      title: dict.admin_kpi_courses_title,
      value: `${toLocale(Object.keys(courses).length)} ${dict.admin_unit_courses}`,
      numericValue: Object.keys(courses).length,
      unit: dict.admin_unit_courses,
      sublabel: dict.admin_kpi_courses_sub,
      icon: Headphones,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
    {
      id: 'orders',
      serial: '[ ۰۳ ]',
      title: dict.admin_kpi_orders_title,
      value: `${toLocale(orders.length)} ${dict.admin_unit_orders}`,
      numericValue: orders.length,
      unit: dict.admin_unit_orders,
      sublabel: dict.admin_kpi_orders_sub,
      icon: ShoppingBag,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
    {
      id: 'drm',
      serial: '[ ۰۴ ]',
      title: dict.admin_kpi_drm_title,
      value: `${toLocale(activeDrmCount)} ${dict.admin_unit_licenses}`,
      numericValue: activeDrmCount,
      unit: dict.admin_unit_licenses,
      sublabel: dict.admin_kpi_drm_sub,
      icon: Radio,
      colorClass: 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
    },
  ];

  const chartDataByRange: Record<string, BarChartDataPoint[]> = {
    '7days': [
      { id: 'd1', label: dict.chart_day_sat, value: 1200000, formattedValue: `۱.۲m` },
      { id: 'd2', label: dict.chart_day_sun, value: 850000, formattedValue: `۸۵۰k` },
      { id: 'd3', label: dict.chart_day_mon, value: 2400000, formattedValue: `۲.۴m` },
      { id: 'd4', label: dict.chart_day_tue, value: 1600000, formattedValue: `۱.۶m` },
      { id: 'd5', label: dict.chart_day_wed, value: 900000, formattedValue: `۹۰۰k` },
      { id: 'd6', label: dict.chart_day_thu, value: 3100000, formattedValue: `۳.۱m` },
      { id: 'd7', label: dict.chart_day_fri, value: 450000, formattedValue: `۴۵۰k` },
    ],
    '30days': [
      { id: 'w1', label: dict.chart_week_1, value: 18500000, formattedValue: `۱۸.۵m` },
      { id: 'w2', label: dict.chart_week_2, value: 24000000, formattedValue: `۲۴m` },
      { id: 'w3', label: dict.chart_week_3, value: 21200000, formattedValue: `۲۱.۲m` },
      { id: 'w4', label: dict.chart_week_4, value: 29800000, formattedValue: `۲۹.۸m` },
    ],
  };

  const timeRanges = [
    { id: '7days', label: dict.admin_range_7days },
    { id: '30days', label: dict.admin_range_30days },
  ];

  return (
    <div className="space-y-6 text-start">
      <KpiMetricStrip metrics={metrics} />

      <MinimalistBarChart
        title={dict.admin_chart_title}
        subtitle={dict.admin_chart_subtitle}
        data={chartDataByRange[activeRange] || chartDataByRange['30days']}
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

        {/* Mobile Card List */}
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

        {/* Desktop Table */}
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
                  <td className="py-3 px-4 text-zinc-500 truncate max-w-xs">{log.details}</td>
                  <td className="py-3 ps-4 font-num text-zinc-500 whitespace-nowrap">{log.timestamp}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Built-in AI Observability, LangGraph & Feedback Panel */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
              <span>پایش دستیار هوشمند (LangGraph و بازخوردها)</span>
            </h3>
            <p className="text-[11px] text-[#6E655F] dark:text-[#A89F96] mt-0.5">
              بازخوردهای مثبت به‌صورت خودکار وارد حافظه RAG چت‌بات می‌شوند تا پاسخ‌های بعدی دقیق‌تر شوند.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            <span
              className={`px-2.5 py-1 rounded-lg font-medium border ${
                aiObs?.langfuse_configured
                  ? 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/20'
                  : 'bg-zinc-100 dark:bg-zinc-800 text-zinc-500 border-zinc-200 dark:border-zinc-700'
              }`}
            >
              Langfuse: {aiObs?.langfuse_configured ? 'متصل' : 'داخلی فعال'}
            </span>
            <span
              className={`px-2.5 py-1 rounded-lg font-medium border ${
                aiObs?.langsmith_configured
                  ? 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/20'
                  : 'bg-zinc-100 dark:bg-zinc-800 text-zinc-500 border-zinc-200 dark:border-zinc-700'
              }`}
            >
              LangSmith: {aiObs?.langsmith_configured ? 'متصل' : 'داخلی فعال'}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="rounded-xl bg-[#FAF8F5] dark:bg-[#141210] border border-[#E6DFD5] dark:border-[#2A2622] p-3">
            <span className="text-[11px] text-[#6E655F] dark:text-[#A89F96] block">کل گفتگوها</span>
            <span className="text-lg font-bold font-num text-[#1F1A17] dark:text-[#FAF7F2]">
              {toLocale(aiObs?.total_threads ?? 0)}
            </span>
          </div>
          <div className="rounded-xl bg-[#FAF8F5] dark:bg-[#141210] border border-[#E6DFD5] dark:border-[#2A2622] p-3">
            <span className="text-[11px] text-[#6E655F] dark:text-[#A89F96] block">کل پیام‌ها</span>
            <span className="text-lg font-bold font-num text-[#1F1A17] dark:text-[#FAF7F2]">
              {toLocale(aiObs?.total_messages ?? 0)}
            </span>
          </div>
          <div className="rounded-xl bg-emerald-500/5 border border-emerald-500/20 p-3">
            <span className="text-[11px] text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
              <ThumbsUp className="w-3 h-3" />
              <span>تاییدشده (در RAG)</span>
            </span>
            <span className="text-lg font-bold font-num text-emerald-700 dark:text-emerald-400">
              {toLocale(aiObs?.positive_feedback_count ?? 0)}
            </span>
          </div>
          <div className="rounded-xl bg-rose-500/5 border border-rose-500/20 p-3">
            <span className="text-[11px] text-rose-600 dark:text-rose-400 flex items-center gap-1">
              <ThumbsDown className="w-3 h-3" />
              <span>نیازمند بازبینی</span>
            </span>
            <span className="text-lg font-bold font-num text-rose-600 dark:text-rose-400">
              {toLocale(aiObs?.negative_feedback_count ?? 0)}
            </span>
          </div>
        </div>

        {aiObs && aiObs.active_llm_providers.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-zinc-500">
            <span className="font-bold text-zinc-700 dark:text-zinc-300">مسیر فعال LLM:</span>
            {aiObs.active_llm_providers.map((p) => (
              <span
                key={p}
                className="px-2 py-0.5 rounded-md bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] font-mono"
              >
                {p}
              </span>
            ))}
          </div>
        )}

        {aiObs && aiObs.recent_items.length > 0 ? (
          <div className="space-y-2.5">
            {aiObs.recent_items.slice(0, 5).map((item) => (
              <div
                key={item.id}
                className="rounded-xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5]/70 dark:bg-[#141210]/70 p-3 text-xs space-y-1.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="font-bold text-zinc-900 dark:text-zinc-100 line-clamp-1">
                    {item.question || 'پرسش دانشجو'}
                  </span>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {item.agent_trace && item.agent_trace.length > 0 && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-zinc-100 dark:bg-zinc-800 text-[10px] text-zinc-600 dark:text-zinc-300 font-num">
                        <GitBranch className="w-3 h-3 text-[#B85D36]" />
                        {toLocale(item.agent_trace.length)} گره
                      </span>
                    )}
                    {item.feedback === 'up' && (
                      <span className="px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 text-[10px] font-bold">
                        👍 تاییدشده
                      </span>
                    )}
                    {item.feedback === 'down' && (
                      <span className="px-2 py-0.5 rounded-md bg-rose-500/10 text-rose-600 dark:text-rose-400 text-[10px] font-bold">
                        👎 نیازمند اصلاح
                      </span>
                    )}
                  </div>
                </div>
                <p className="text-[11px] text-zinc-500 line-clamp-2">{item.reply}</p>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-zinc-400 py-2">
            هنوز گفتگوی ثبت‌شده‌ای برای پایش وجود ندارد.
          </p>
        )}
      </div>
    </div>
  );
}
