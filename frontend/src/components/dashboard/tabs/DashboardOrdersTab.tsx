'use client';

import React, { useEffect, useState } from 'react';
import {
  FileText,
  CheckCircle2,
  Clock,
  AlertCircle,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { apiClient } from '@/services/apiClient';
import { OrderDetail } from '@/types';
import { toLocaleDigits } from '@/lib/data';

function getOrderStatusMeta(status: string, currentLang: string) {
  const s = (status || '').toLowerCase();
  if (s === 'paid' || s === 'completed') {
    return {
      label: currentLang === 'en' ? 'Paid' : currentLang === 'ar' ? 'مدفوع' : 'پرداخت موفق',
      cls: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-400',
      icon: 'ok' as const,
    };
  }
  if (s === 'failed' || s === 'cancelled') {
    return {
      label: currentLang === 'en' ? 'Failed' : currentLang === 'ar' ? 'فشل' : 'ناموفق',
      cls: 'bg-rose-50 text-rose-700 dark:bg-rose-950/40 dark:text-rose-400',
      icon: 'err' as const,
    };
  }
  if (s === 'needs_reconciliation' || s === 'refund_required') {
    return {
      label: currentLang === 'en' ? 'Under Review' : currentLang === 'ar' ? 'قيد المراجعة' : 'در حال بررسی',
      cls: 'bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-400',
      icon: 'wait' as const,
    };
  }
  return {
    label: currentLang === 'en' ? 'Pending Payment' : currentLang === 'ar' ? 'بانتظار الدفع' : 'در انتظار پرداخت',
    cls: 'bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300',
    icon: 'wait' as const,
  };
}

export function DashboardOrdersTab() {
  const { currentLang } = useLanguage();
  const [orders, setOrders] = useState<OrderDetail[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setErrorMsg(null);
    apiClient.orders
      .myOrders()
      .then((rows) => {
        if (active) setOrders(Array.isArray(rows) ? rows : []);
      })
      .catch((err) => {
        console.error('Failed loading user orders:', err);
        if (active) {
          setErrorMsg(
            currentLang === 'en'
              ? 'Could not load invoices right now.'
              : currentLang === 'ar'
              ? 'تعذر تحميل الفواتير حالياً.'
              : 'بارگذاری فهرست فاکتورها در حال حاضر با خطا مواجه شد.'
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [currentLang]);

  const title = currentLang === 'en'
    ? 'Course Enrollment Invoices'
    : currentLang === 'ar'
    ? 'سجلات وفواتير التسجيل في الدورات'
    : 'فاکتورها و سوابق ثبت‌نام دوره‌ها';

  const subtitle = currentLang === 'en'
    ? 'Official tuition payment receipts and course registrations history'
    : currentLang === 'ar'
    ? 'إيصالات السداد الرسمية وسجل الدورات المسجلة في الحساب'
    : 'رسید پرداخت‌های رسمی و تاریخچه دوره‌های ثبت‌نام‌شده';

  const colInvoice = currentLang === 'en' ? 'Invoice ID' : currentLang === 'ar' ? 'رقم الفاتورة' : 'شماره فاکتور';
  const colItem = currentLang === 'en' ? 'Order Items' : currentLang === 'ar' ? 'عنوان الطلب' : 'اقلام سفارش';
  const colAmount = currentLang === 'en' ? 'Amount' : currentLang === 'ar' ? 'المبلغ' : 'مبلغ کل';
  const colStatus = currentLang === 'en' ? 'Status' : currentLang === 'ar' ? 'الحالة' : 'وضعیت پرداخت';
  const colDate = currentLang === 'en' ? 'Date' : currentLang === 'ar' ? 'التاريخ' : 'تاریخ ثبت';

  const formatAmount = (amount: number) => {
    const formatted = Number(amount || 0).toLocaleString(currentLang === 'en' ? 'en-US' : 'fa-IR');
    if (amount <= 0) {
      return currentLang === 'en' ? 'Free' : currentLang === 'ar' ? 'مجاني' : 'رایگان';
    }
    if (currentLang === 'en') return `${formatted} TOMAN`;
    return `${toLocaleDigits(formatted, currentLang)} تومان`;
  };

  const formatDate = (iso?: string | null) => {
    if (!iso) return '—';
    try {
      const d = new Date(iso);
      if (currentLang === 'en') return d.toLocaleDateString('en-US');
      if (currentLang === 'ar') return d.toLocaleDateString('ar-SA');
      return d.toLocaleDateString('fa-IR');
    } catch {
      return iso.split('T')[0];
    }
  };

  return (
    <div className="space-y-6 text-start">
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] flex items-center gap-2">
            <FileText className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <span>{title}</span>
          </h2>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-0.5">
            {subtitle}
          </p>
        </div>
      </div>

      <div className="surface-card rounded-[20px] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-start">
            <thead>
              <tr className="border-b border-[#E6DFD5]/80 dark:border-[#2A2622] text-[#6E655F] dark:text-[#A89F96] bg-[#F7F4EF]/70 dark:bg-[#141210]/60">
                <th scope="col" className="py-3.5 px-4 font-medium text-start">{colInvoice}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start">{colItem}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start">{colAmount}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start">{colStatus}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start">{colDate}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E6DFD5]/60 dark:divide-[#2A2622]">
              {loading ? (
                <tr>
                  <td colSpan={5} className="py-10 text-center text-[#8C827A] dark:text-[#A89F96]">
                    {currentLang === 'en' ? 'Loading invoices...' : currentLang === 'ar' ? 'جاري التحميل...' : 'در حال بارگذاری فاکتورها...'}
                  </td>
                </tr>
              ) : errorMsg ? (
                <tr>
                  <td colSpan={5} className="py-10 text-center text-rose-600 dark:text-rose-400">
                    {errorMsg}
                  </td>
                </tr>
              ) : orders.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-10 text-center text-[#8C827A] dark:text-[#A89F96]">
                    {currentLang === 'en'
                      ? 'No enrollment invoices found yet.'
                      : currentLang === 'ar'
                      ? 'لا توجد فواتير تسجيل حتى الآن.'
                      : 'هنوز فاکتور ثبت‌نامی در سامانه ثبت نشده است.'}
                  </td>
                </tr>
              ) : (
                orders.map((ord) => {
                  const statusMeta = getOrderStatusMeta(ord.status, currentLang);
                  const itemTitles = ord.items?.length
                    ? ord.items.map((it) => it.title).join('، ')
                    : `${toLocaleDigits(ord.items_count, currentLang)} مورد`;
                  return (
                    <tr key={ord.order_id} className="hover:bg-[#FBF0EB]/50 dark:hover:bg-[#E08A63]/5 transition-colors cursor-default">
                      <td className="py-3.5 px-4 font-num tabular-nums text-[#8C827A] dark:text-[#A89F96]">
                        <bdi dir="ltr">{ord.order_id}</bdi>
                      </td>
                      <td className="py-3.5 px-4 font-medium text-[#1F1A17] dark:text-[#FAF7F2]">{itemTitles}</td>
                      <td className="py-3.5 px-4 font-bold text-[#B85D36] dark:text-[#E08A63] font-num tabular-nums">
                        {formatAmount(ord.total_amount)}
                      </td>
                      <td className="py-3.5 px-4">
                        <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-medium ${statusMeta.cls}`}>
                          {statusMeta.icon === 'ok' ? (
                            <CheckCircle2 className="w-3 h-3" />
                          ) : statusMeta.icon === 'err' ? (
                            <AlertCircle className="w-3 h-3" />
                          ) : (
                            <Clock className="w-3 h-3" />
                          )}
                          <span>{statusMeta.label}</span>
                        </span>
                      </td>
                      <td className="py-3.5 px-4 font-num tabular-nums text-[#8C827A] dark:text-[#A89F96]">
                        {formatDate(ord.created_at)}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
