'use client';

import React, { useState } from 'react';
import {
  ShieldAlert,
  ShieldCheck,
  Radio,
  Lock,
  Clock,
  Trash2,
  RefreshCw,
  Smartphone,
  Laptop,
} from 'lucide-react';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { UndoDeleteBar, useUndoDelete } from '@/components/ui/UndoDeleteBar';

export function AdminDrmTab() {
  const { drmSessions, revokeDrmSession } = useData();
  const { toLocale, dict } = useLanguage();

  const { pending, triggerDelete, undo, expire, isPending } = useUndoDelete();

  const visibleSessions = drmSessions.filter((s) => !isPending(s.id));
  const activeCount = visibleSessions.filter((s) => s.status === 'فعال').length;

  return (
    <div className="space-y-6 text-start">
      {/* Top Banner */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-[#B85D36]"></span>
            <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
              <span>{dict.admin_drm_title}</span>
            </h2>
          </div>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-1">
            {dict.admin_drm_desc}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="px-3.5 py-1.5 rounded-xl surface-inset text-xs text-[#6E655F] dark:text-[#A89F96]">
            <span>{dict.admin_drm_active_sessions} </span>
            <strong className="text-[#1F1A17] dark:text-[#FAF7F2] font-num tabular-nums font-bold text-sm">
              {toLocale(activeCount)}
            </strong>
          </div>
        </div>
      </div>

      {/* Sessions List (Responsive Cards on Mobile/Tablet + Table on Desktop) */}
      <div className="surface-card rounded-[20px] overflow-hidden">
        {/* Mobile & Tablet Card Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 p-4 lg:hidden">
          {visibleSessions.length === 0 ? (
            <div className="col-span-full py-8 text-center text-xs text-zinc-400">
              نشست استریم فعالی در حال حاضر وجود ندارد.
            </div>
          ) : (
            visibleSessions.map((session) => (
              <div
                key={`card-${session.id}`}
                className="rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5]/70 dark:bg-[#141210]/70 p-3.5 flex flex-col gap-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-bold text-zinc-900 dark:text-zinc-100 text-xs" dir="ltr">
                    {session.phone}
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded-md text-[11px] font-medium whitespace-nowrap ${
                      session.status === 'فعال'
                        ? 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63]'
                        : 'bg-zinc-200 dark:bg-zinc-800 text-zinc-500'
                    }`}
                  >
                    {session.status === 'فعال' ? dict.admin_coupons_status_active : dict.admin_coupons_status_inactive}
                  </span>
                </div>
                <div className="text-xs font-medium text-zinc-800 dark:text-zinc-200 line-clamp-1">
                  {session.courseTitle} — <span className="text-zinc-500">{session.chapterTitle}</span>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-500 pt-2 border-t border-[#E6DFD5]/70 dark:border-[#2A2622]">
                  <span className="font-mono">{session.ip} • {session.watermarkUid}</span>
                  {session.status === 'فعال' && (
                    <button
                      type="button"
                      onClick={() =>
                        triggerDelete({
                          id: session.id,
                          title: `نشست ${session.phone}`,
                          verb: 'ابطال شد',
                          accent: '#B85D36',
                          onCommit: () => revokeDrmSession(session.id),
                        })
                      }
                      className="px-2.5 py-1 rounded-lg bg-rose-50 text-rose-700 hover:bg-rose-100 dark:bg-rose-950/40 dark:text-rose-300 text-[11px] font-bold transition active:scale-95 cursor-pointer"
                    >
                      {dict.admin_drm_btn_revoke}
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Desktop Table */}
        <div className="hidden lg:block overflow-x-auto">
          <table className="w-full min-w-[860px] text-xs text-start">
            <thead>
              <tr className="border-b border-[#E6DFD5]/80 dark:border-[#2A2622] text-[#6E655F] dark:text-[#A89F96] bg-[#F7F4EF]/70 dark:bg-[#141210]/60">
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_drm_th_user}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start min-w-[180px]">{dict.admin_drm_th_course}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start">{dict.admin_drm_th_chapter}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_drm_th_ip}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_drm_th_watermark}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_drm_th_status}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_drm_th_actions}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
              {visibleSessions.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-zinc-400">
                    نشست استریم فعالی در حال حاضر وجود ندارد.
                  </td>
                </tr>
              ) : (
                visibleSessions.map((session) => (
                  <tr key={session.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40 transition">
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span className="font-mono font-bold text-zinc-900 dark:text-zinc-100 block" dir="ltr">
                        {session.phone}
                      </span>
                      <span className="font-mono text-[11px] text-zinc-400 block mt-0.5">{session.id}</span>
                    </td>
                    <td className="py-3.5 px-4 font-medium text-zinc-800 dark:text-zinc-200 min-w-[180px]">
                      {session.courseTitle}
                    </td>
                    <td className="py-3.5 px-4 text-zinc-600 dark:text-zinc-400">
                      {session.chapterTitle}
                    </td>
                    <td className="py-3.5 px-4 font-mono text-zinc-500 whitespace-nowrap">
                      <div>{session.ip}</div>
                      <div className="text-[11px] text-zinc-400 mt-0.5">{session.device}</div>
                    </td>
                    <td className="py-3.5 px-4 font-mono text-[11px] text-[#B85D36] font-bold whitespace-nowrap">
                      {session.watermarkUid}
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span
                        className={`px-2.5 py-1 rounded-md text-[11px] font-medium whitespace-nowrap ${
                          session.status === 'فعال'
                            ? 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63]'
                            : 'bg-zinc-200 dark:bg-zinc-800 text-zinc-500'
                        }`}
                      >
                        {session.status === 'فعال' ? dict.admin_coupons_status_active : dict.admin_coupons_status_inactive}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      {session.status === 'فعال' && (
                        <button
                          type="button"
                          onClick={() =>
                            triggerDelete({
                              id: session.id,
                              title: `نشست ${session.phone}`,
                              verb: 'ابطال شد',
                              accent: '#B85D36',
                              onCommit: () => revokeDrmSession(session.id),
                            })
                          }
                          className="px-3 py-1.5 rounded-lg bg-rose-50 text-rose-700 hover:bg-rose-100 dark:bg-rose-950/40 dark:text-rose-300 dark:hover:bg-rose-900/50 text-[11px] font-bold transition active:scale-95 cursor-pointer whitespace-nowrap"
                        >
                          {dict.admin_drm_btn_revoke}
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <UndoDeleteBar pending={pending} onUndo={undo} onExpire={expire} />
    </div>
  );
}
