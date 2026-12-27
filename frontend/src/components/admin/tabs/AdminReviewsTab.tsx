'use client';

import React, { useState, useEffect, useCallback } from 'react';
import {
  Star,
  Trash2,
  ShieldAlert,
  Search,
  CheckCircle2,
  AlertTriangle,
  Loader2,
  MessageSquare,
  Users,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { apiClient } from '@/services/apiClient';
import { AdminCourseReview } from '@/types';
import { toast } from 'sonner';
import { AdminConfirmDialog } from '../AdminConfirmDialog';
import { UndoDeleteBar, useUndoDelete } from '@/components/ui/UndoDeleteBar';

export function AdminReviewsTab() {
  const { dict, toLocale } = useLanguage();

  const [reviews, setReviews] = useState<AdminCourseReview[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);
  const [userToToggleBan, setUserToToggleBan] = useState<{ userId: string; isBanned: boolean } | null>(null);
  const [isProcessingAction, setIsProcessingAction] = useState(false);

  const { pending, triggerDelete, undo, expire, isPending } = useUndoDelete();

  const fetchReviews = useCallback(async () => {
    try {
      const data = await apiClient.admin.getReviews();
      setReviews(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error('Failed fetching admin reviews:', err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchReviews();
  }, [fetchReviews]);

  const commitDeleteReview = async (reviewId: string) => {
    await apiClient.admin.deleteReview(reviewId);
    toast.success('دیدگاه با موفقیت حذف شد.');
    await fetchReviews();
  };

  const confirmToggleBanUser = async () => {
    if (!userToToggleBan) return;
    setIsProcessingAction(true);
    try {
      await apiClient.admin.banUserComments(userToToggleBan.userId, !userToToggleBan.isBanned);
      toast.success(userToToggleBan.isBanned ? 'دسترسی ارسال دیدگاه برای کاربر بازگردانده شد.' : 'ارسال دیدگاه توسط این کاربر مسدود شد.');
      setUserToToggleBan(null);
      await fetchReviews();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'خطا در تغییر وضعیت دسترسی کاربر');
    } finally {
      setIsProcessingAction(false);
    }
  };

  const filtered = reviews.filter((r) => {
    if (isPending(r.id)) return false;
    const q = searchQuery.trim().toLowerCase();
    if (!q) return true;
    return (
      r.user_name.toLowerCase().includes(q) ||
      (r.user_phone && r.user_phone.includes(q)) ||
      (r.course_title && r.course_title.toLowerCase().includes(q)) ||
      r.comment.toLowerCase().includes(q)
    );
  });

  const totalReviews = reviews.length;
  const avgRating = totalReviews > 0
    ? (reviews.reduce((acc, r) => acc + r.rating, 0) / totalReviews).toFixed(1)
    : '5.0';
  const bannedCount = reviews.filter((r) => r.is_user_banned).length;

  return (
    <div className="space-y-6 text-start">
      {/* 3 Metrics Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="surface-card rounded-[20px] p-5 flex items-center justify-between">
          <div>
            <span className="text-xs text-[#6E655F] dark:text-[#A89F96] block font-medium">
              تعداد کل دیدگاه‌ها
            </span>
            <span className="text-xl font-bold font-num tabular-nums text-[#1F1A17] dark:text-[#FAF7F2] mt-1 block">
              {toLocale(totalReviews)}
            </span>
          </div>
          <div className="w-10 h-10 rounded-xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center">
            <MessageSquare className="w-5 h-5" />
          </div>
        </div>

        <div className="surface-card rounded-[20px] p-5 flex items-center justify-between">
          <div>
            <span className="text-xs text-[#6E655F] dark:text-[#A89F96] block font-medium">
              میانگین ارزیابی دوره‌ها
            </span>
            <span className="text-xl font-bold font-num tabular-nums text-[#B85D36] dark:text-[#E08A63] mt-1 block">
              {toLocale(avgRating)} / ۵
            </span>
          </div>
          <div className="w-10 h-10 rounded-xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#D49A4E] flex items-center justify-center">
            <Star className="w-5 h-5 fill-current" />
          </div>
        </div>

        <div className="surface-card rounded-[20px] p-5 flex items-center justify-between">
          <div>
            <span className="text-xs text-[#6E655F] dark:text-[#A89F96] block font-medium">
              کاربران مسدودشده از ثبت نظر
            </span>
            <span className="text-xl font-bold font-num tabular-nums text-red-600 dark:text-red-400 mt-1 block">
              {toLocale(bannedCount)}
            </span>
          </div>
          <div className="w-10 h-10 rounded-xl bg-red-500/10 text-red-600 dark:text-red-400 flex items-center justify-center">
            <ShieldAlert className="w-5 h-5" />
          </div>
        </div>
      </div>

      {/* Search Input Bar */}
      <div className="surface-card rounded-[20px] p-4 flex items-center gap-3">
        <Search className="w-4 h-4 text-[#8C827A] shrink-0" />
        <input
          type="text"
          aria-label="جستجو در دیدگاه‌ها"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="جستجو در نام دانشجو، شماره تماس، عنوان دوره یا متن دیدگاه..."
          className="flex-1 bg-transparent text-xs sm:text-sm outline-none text-[#1F1A17] dark:text-[#FAF7F2] placeholder-[#8C827A]"
        />
        {searchQuery && (
          <button
            type="button"
            onClick={() => setSearchQuery('')}
            className="text-xs text-[#8C827A] hover:text-[#1F1A17] dark:hover:text-[#FAF7F2] cursor-pointer"
          >
            پاکسازی
          </button>
        )}
      </div>

      {/* Table / List */}
      <div className="surface-card rounded-[20px] overflow-hidden">
        {isLoading ? (
          <div className="py-16 text-center">
            <Loader2 className="w-6 h-6 animate-spin mx-auto text-[#B85D36]" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="py-16 text-center text-[#8C827A] text-xs sm:text-sm">
            دیدگاهی یافت نشد.
          </div>
        ) : (
          <>
            {/* Mobile & Tablet Card Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 p-4 lg:hidden">
              {filtered.map((rev) => (
                <div
                  key={`card-${rev.id}`}
                  className="rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5]/70 dark:bg-[#141210]/70 p-3.5 flex flex-col gap-2.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <span className="font-bold text-zinc-900 dark:text-zinc-100 text-xs line-clamp-1">
                        {rev.course_title || rev.course_id}
                      </span>
                      <span className="text-[11px] text-zinc-500 block mt-0.5">
                        {rev.user_name} {rev.user_phone ? `(${toLocale(rev.user_phone)})` : ''}
                      </span>
                    </div>
                    <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-500/10 text-amber-700 dark:text-amber-300 font-bold font-num text-[11px] shrink-0">
                      <Star className="w-3 h-3 fill-amber-500 text-amber-500" />
                      <span>{toLocale(rev.rating)}</span>
                    </div>
                  </div>
                  <p className="text-xs text-zinc-700 dark:text-zinc-300 line-clamp-3 leading-relaxed">
                    {rev.comment}
                  </p>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#E6DFD5]/70 dark:border-[#2A2622]">
                    {rev.is_user_banned ? (
                      <span className="px-2 py-0.5 rounded-full bg-red-500/10 text-red-600 dark:text-red-400 text-[10px] font-bold border border-red-500/20">
                        مسدود از ثبت نظر
                      </span>
                    ) : (
                      <span className="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 text-[10px] font-medium border border-emerald-500/20">
                        فعال
                      </span>
                    )}
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={actionLoadingId === rev.user_id}
                        onClick={() => setUserToToggleBan({ userId: rev.user_id, isBanned: Boolean(rev.is_user_banned) })}
                        className={`px-2.5 py-1 rounded-lg border text-[11px] font-medium transition cursor-pointer flex items-center gap-1 ${
                          rev.is_user_banned
                            ? 'border-emerald-500/30 text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950/20'
                            : 'border-amber-500/30 text-amber-700 dark:text-amber-400 hover:bg-amber-50 dark:hover:bg-amber-950/20'
                        }`}
                      >
                        <ShieldAlert className="w-3 h-3" />
                        <span>
                          {rev.is_user_banned ? dict.course_reviews_admin_unban : dict.course_reviews_admin_ban}
                        </span>
                      </button>
                      <button
                        type="button"
                        disabled={actionLoadingId === rev.id}
                        onClick={() =>
                          triggerDelete({
                            id: rev.id,
                            title: `دیدگاه ${rev.user_name}`,
                            onCommit: () => commitDeleteReview(rev.id),
                          })
                        }
                        className="px-2.5 py-1 rounded-lg bg-red-500/10 text-red-600 dark:text-red-400 hover:bg-red-500/20 text-[11px] font-medium transition cursor-pointer flex items-center gap-1"
                      >
                        <Trash2 className="w-3 h-3" />
                        <span>{dict.course_reviews_admin_delete}</span>
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Desktop Table */}
            <div className="hidden lg:block overflow-x-auto">
              <table className="w-full min-w-[820px] text-xs text-start">
                <thead className="bg-[#F7F4EF]/70 dark:bg-[#141210]/60 border-b border-[#E6DFD5]/80 dark:border-[#2A2622] text-[#6E655F] dark:text-[#A89F96] font-bold">
                  <tr>
                    <th scope="col" className="px-4 py-3.5 text-start min-w-[180px]">دوره</th>
                    <th scope="col" className="px-4 py-3.5 text-start whitespace-nowrap">دانشجو</th>
                    <th scope="col" className="px-4 py-3.5 text-center whitespace-nowrap">امتیاز</th>
                    <th scope="col" className="px-4 py-3.5 text-start min-w-[220px]">دیدگاه</th>
                    <th scope="col" className="px-4 py-3.5 text-center whitespace-nowrap">وضعیت کاربر</th>
                    <th className="px-4 py-3 text-end whitespace-nowrap">عملیات مدیریت</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
                  {filtered.map((rev) => (
                    <tr key={rev.id} className="hover:bg-zinc-50/50 dark:hover:bg-zinc-800/30 transition">
                      <td className="px-4 py-3.5 min-w-[180px] max-w-[220px]">
                        <span className="font-bold text-zinc-900 dark:text-zinc-100 line-clamp-1">
                          {rev.course_title || rev.course_id}
                        </span>
                        {rev.created_at && (
                          <span className="text-[11px] text-zinc-400 block font-num">
                            {toLocale(new Date(rev.created_at).toLocaleDateString('fa-IR'))}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <span className="font-bold text-zinc-900 dark:text-zinc-100 block">
                          {rev.user_name}
                        </span>
                        {rev.user_phone && (
                          <span className="text-[11px] text-zinc-400 font-num block">
                            {toLocale(rev.user_phone)}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3.5 text-center whitespace-nowrap">
                        <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-500/10 text-amber-700 dark:text-amber-300 font-bold font-num">
                          <Star className="w-3 h-3 fill-amber-500 text-amber-500" />
                          <span>{toLocale(rev.rating)}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3.5 min-w-[220px] max-w-xs text-zinc-700 dark:text-zinc-300">
                        <p className="line-clamp-2 leading-relaxed">
                          {rev.comment}
                        </p>
                      </td>
                      <td className="px-4 py-3.5 text-center whitespace-nowrap">
                        {rev.is_user_banned ? (
                          <span className="px-2 py-0.5 rounded-full bg-red-500/10 text-red-600 dark:text-red-400 text-[10px] font-bold border border-red-500/20">
                            مسدود از ثبت نظر
                          </span>
                        ) : (
                          <span className="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 text-[10px] font-medium border border-emerald-500/20">
                            فعال
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3.5 text-end whitespace-nowrap">
                        <div className="inline-flex items-center gap-2">
                          <button
                            type="button"
                            disabled={actionLoadingId === rev.user_id}
                            onClick={() => setUserToToggleBan({ userId: rev.user_id, isBanned: Boolean(rev.is_user_banned) })}
                            className={`px-2.5 py-1 rounded-lg border text-[11px] font-medium transition cursor-pointer flex items-center gap-1 ${
                              rev.is_user_banned
                                ? 'border-emerald-500/30 text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950/20'
                                : 'border-amber-500/30 text-amber-700 dark:text-amber-400 hover:bg-amber-50 dark:hover:bg-amber-950/20'
                            }`}
                          >
                            <ShieldAlert className="w-3 h-3" />
                            <span>
                              {rev.is_user_banned ? dict.course_reviews_admin_unban : dict.course_reviews_admin_ban}
                            </span>
                          </button>
                          <button
                            type="button"
                            disabled={actionLoadingId === rev.id}
                            onClick={() =>
                              triggerDelete({
                                id: rev.id,
                                title: `دیدگاه ${rev.user_name}`,
                                onCommit: () => commitDeleteReview(rev.id),
                              })
                            }
                            className="px-2.5 py-1 rounded-lg bg-red-500/10 text-red-600 dark:text-red-400 hover:bg-red-500/20 text-[11px] font-medium transition cursor-pointer flex items-center gap-1"
                          >
                            <Trash2 className="w-3 h-3" />
                            <span>{dict.course_reviews_admin_delete}</span>
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

      <UndoDeleteBar pending={pending} onUndo={undo} onExpire={expire} />

      {/* Confirmation Dialog for Toggling User Ban */}
      <AdminConfirmDialog
        isOpen={Boolean(userToToggleBan)}
        title={userToToggleBan?.isBanned ? 'لغو مسدودیت ارسال دیدگاه' : 'مسدودسازی دسترسی کاربر'}
        description={
          userToToggleBan?.isBanned
            ? 'آیا مایل به بازگرداندن دسترسی این دانشجو برای ارسال دیدگاه‌ها و مباحثات هستید؟'
            : 'آیا از مسدود کردن این کاربر برای ارسال نظرات و دیدگاه‌های جدید اطمینان دارید؟'
        }
        confirmLabel={userToToggleBan?.isBanned ? 'لغو مسدودیت' : 'مسدود کردن کاربر'}
        variant={userToToggleBan?.isBanned ? 'primary' : 'warning'}
        isLoading={isProcessingAction}
        onConfirm={confirmToggleBanUser}
        onClose={() => setUserToToggleBan(null)}
      />
    </div>
  );
}
