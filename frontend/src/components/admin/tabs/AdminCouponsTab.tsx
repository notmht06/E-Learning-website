'use client';

import React, { useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  Tag,
  Plus,
  Trash2,
  X,
  CheckCircle2,
} from 'lucide-react';
import { useData, CouponRecord } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { UndoDeleteBar, useUndoDelete } from '@/components/ui/UndoDeleteBar';

export function AdminCouponsTab() {
  const { coupons, addCoupon, toggleCoupon, deleteCoupon } = useData();
  const { toLocale, dict } = useLanguage();

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [code, setCode] = useState('');
  const [percent, setPercent] = useState('20');
  const [maxUses, setMaxUses] = useState('50');
  const [expiresAt, setExpiresAt] = useState('');
  const [desc, setDesc] = useState('');

  const { pending, triggerDelete, undo, expire, isPending } = useUndoDelete();
  const reduceMotion = useReducedMotion() ?? false;

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!code.trim()) return;

    const newCoupon: CouponRecord = {
      code: code.trim().toUpperCase(),
      discountPercent: Number(percent) || 10,
      maxUses: Math.max(1, parseInt(maxUses, 10) || 50),
      usedCount: 0,
      expiresAt: expiresAt ? `${expiresAt}T23:59:59` : '',
      isActive: true,
    };

    addCoupon(newCoupon);
    setIsModalOpen(false);
    setCode('');
    setPercent('20');
    setMaxUses('50');
    setExpiresAt('');
    setDesc('');
  };

  const visibleCoupons = coupons.filter((c) => !isPending(c.code));

  return (
    <div className="space-y-6 text-start">
      {/* Top Header */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            {dict.admin_coupons_title}
          </h2>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-1">
            {dict.admin_coupons_desc}
          </p>
        </div>

        <button
          type="button"
          onClick={() => setIsModalOpen(true)}
          className="px-4 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold shadow-xs transition active:scale-95 flex items-center gap-2 cursor-pointer shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
        >
          <Plus className="w-4 h-4" />
          <span>{dict.admin_coupons_btn_add}</span>
        </button>
      </div>

      {/* Coupons List (Responsive Cards on Mobile/Tablet + Table on Desktop) */}
      <div className="surface-card rounded-[20px] overflow-hidden">
        {/* Mobile & Tablet Card Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-4 lg:hidden">
          {visibleCoupons.length === 0 ? (
            <div className="col-span-full py-8 text-center text-xs text-zinc-400">
              هیچ کد تخفیفی ثبت نشده است.
            </div>
          ) : (
            visibleCoupons.map((c) => (
              <div
                key={`card-${c.code}`}
                className="rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5]/70 dark:bg-[#141210]/70 p-3.5 flex flex-col gap-2.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-bold text-zinc-900 dark:text-zinc-100 text-sm" style={{ fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace' }}>
                    <bdi dir="ltr">{c.code}</bdi>
                  </span>
                  <span className="font-num font-bold text-[#B85D36] text-sm">
                    {toLocale(c.discountPercent)}٪
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-zinc-600 dark:text-zinc-400">
                  <span className="font-num whitespace-nowrap">
                    {toLocale(c.usedCount)} {dict.ongoing_session_of} {c.maxUses > 0 ? toLocale(c.maxUses) : dict.admin_coupons_unlimited}
                    {(c.reservedCount ?? 0) > 0 ? ` (${toLocale(c.reservedCount ?? 0)} ${dict.admin_coupons_reserved})` : ''}
                  </span>
                  <span className="font-num whitespace-nowrap">• {c.expiresAt || dict.admin_coupons_no_expiry}</span>
                  <span
                    className={`ms-auto px-2 py-0.5 rounded-md font-medium whitespace-nowrap ${
                      c.isActive
                        ? 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63]'
                        : 'bg-zinc-200 dark:bg-zinc-800 text-zinc-500'
                    }`}
                  >
                    {c.isActive ? dict.admin_coupons_status_active : dict.admin_coupons_status_inactive}
                  </span>
                </div>
                <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#E6DFD5]/70 dark:border-[#2A2622]">
                  <button
                    type="button"
                    onClick={() => toggleCoupon(c.code)}
                    className="px-3 py-1.5 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-zinc-200 dark:hover:bg-zinc-700 text-zinc-700 dark:text-zinc-300 text-[11px] font-medium transition active:scale-95 cursor-pointer"
                  >
                    {c.isActive ? dict.admin_coupons_btn_deactivate : dict.admin_coupons_btn_activate}
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      triggerDelete({
                        id: c.code,
                        title: `کد تخفیف ${c.code}`,
                        onCommit: () => deleteCoupon(c.code),
                      })
                    }
                    className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition active:scale-95 cursor-pointer"
                    title="حذف کوپن"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Desktop Table */}
        <div className="hidden lg:block overflow-x-auto">
          <table className="w-full min-w-[680px] text-xs text-start">
            <thead>
              <tr className="border-b border-[#E6DFD5]/80 dark:border-[#2A2622] text-[#6E655F] dark:text-[#A89F96] bg-[#F7F4EF]/70 dark:bg-[#141210]/60">
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_coupons_th_code}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_coupons_th_percent}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_coupons_th_usage}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_coupons_th_expires}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_coupons_th_status}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.th_actions}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
              {visibleCoupons.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-zinc-400">
                    هیچ کد تخفیفی ثبت نشده است.
                  </td>
                </tr>
              ) : (
                visibleCoupons.map((c) => (
                  <tr key={c.code} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40 transition">
                    <td className="py-3.5 px-4 font-mono font-bold text-zinc-900 dark:text-zinc-100 text-sm whitespace-nowrap" style={{ fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace' }}>
                      <bdi dir="ltr">{c.code}</bdi>
                    </td>
                    <td className="py-3.5 px-4 font-num font-bold text-[#B85D36] whitespace-nowrap">
                      {toLocale(c.discountPercent)}٪
                    </td>
                    <td className="py-3.5 px-4 font-num text-zinc-600 dark:text-zinc-400 whitespace-nowrap">
                      {toLocale(c.usedCount)} {dict.ongoing_session_of} {c.maxUses > 0 ? toLocale(c.maxUses) : dict.admin_coupons_unlimited}
                      {(c.reservedCount ?? 0) > 0 ? ` (${toLocale(c.reservedCount ?? 0)} ${dict.admin_coupons_reserved})` : ''}
                    </td>
                    <td className="py-3.5 px-4 font-num text-zinc-600 dark:text-zinc-400 whitespace-nowrap">
                      {c.expiresAt || dict.admin_coupons_no_expiry}
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span
                        className={`px-2.5 py-1 rounded-md text-[11px] font-medium whitespace-nowrap ${
                          c.isActive
                            ? 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63]'
                            : 'bg-zinc-200 dark:bg-zinc-800 text-zinc-500'
                        }`}
                      >
                        {c.isActive ? dict.admin_coupons_status_active : dict.admin_coupons_status_inactive}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => toggleCoupon(c.code)}
                          className="px-3 py-1.5 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-zinc-200 dark:hover:bg-zinc-700 text-zinc-700 dark:text-zinc-300 text-[11px] font-medium transition active:scale-95 cursor-pointer whitespace-nowrap"
                        >
                          {c.isActive ? dict.admin_coupons_btn_deactivate : dict.admin_coupons_btn_activate}
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            triggerDelete({
                              id: c.code,
                              title: `کد تخفیف ${c.code}`,
                              onCommit: () => deleteCoupon(c.code),
                            })
                          }
                          className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition active:scale-95 cursor-pointer"
                          title="حذف کوپن"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add Modal */}
      <AnimatePresence>
      {isModalOpen && (
        <motion.div
          key="add-coupon-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="add-coupon-modal-title"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="add-coupon-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-md w-full p-6 space-y-4 text-start shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/60 dark:border-[#2A2622] pb-3">
              <h3 id="add-coupon-modal-title" className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                {dict.admin_coupons_modal_title}
              </h3>
              <button
                type="button"
                aria-label="بستن"
                onClick={() => setIsModalOpen(false)}
                className="w-8 h-8 rounded-xl text-[#8C827A] hover:text-[#1F1A17] dark:hover:text-[#FAF7F2] hover:bg-[#EFECE5] dark:hover:bg-[#2A2622] flex items-center justify-center transition active:scale-95 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCreate} className="space-y-3">
              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.admin_coupons_field_code}
                </label>
                <input
                  type="text"
                  placeholder="مثلاً: ISHRAQ20"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs font-mono font-bold outline-none focus:border-[#B85D36] uppercase transition-colors"
                  required
                />
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.admin_coupons_field_percent}
                </label>
                <input
                  type="number"
                  min="1"
                  max="100"
                  placeholder="20"
                  value={percent}
                  onChange={(e) => setPercent(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] transition-colors"
                  required
                />
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.admin_coupons_field_max_uses}
                </label>
                <input
                  type="number"
                  min="1"
                  max="10000"
                  placeholder="50"
                  value={maxUses}
                  onChange={(e) => setMaxUses(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] transition-colors"
                  required
                />
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.admin_coupons_field_expires}
                </label>
                <input
                  type="date"
                  value={expiresAt}
                  onChange={(e) => setExpiresAt(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] transition-colors"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-zinc-100 dark:border-zinc-800">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
                >
                  {dict.admin_courses_modal_btn_cancel}
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold transition active:scale-95 cursor-pointer shadow-xs"
                >
                  {dict.admin_coupons_btn_submit}
                </button>
              </div>
            </form>
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>

      <UndoDeleteBar pending={pending} onUndo={undo} onExpire={expire} />
    </div>
  );
}
