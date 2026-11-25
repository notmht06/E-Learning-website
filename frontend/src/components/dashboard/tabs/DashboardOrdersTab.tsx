'use client';

import React from 'react';
import {
  FileText,
  CheckCircle2,
} from 'lucide-react';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { toLocaleDigits } from '@/lib/data';

export function DashboardOrdersTab() {
  const { orders } = useData();
  const { currentLang } = useLanguage();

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
  const colItem = currentLang === 'en' ? 'Course Title' : currentLang === 'ar' ? 'عنوان الدورة' : 'عنوان دوره آموزشی';
  const colAmount = currentLang === 'en' ? 'Amount Paid' : currentLang === 'ar' ? 'المبلغ المسدد' : 'مبلغ پرداختی';
  const colStatus = currentLang === 'en' ? 'Status' : currentLang === 'ar' ? 'حالة التسجيل' : 'وضعیت ثبت‌نام';
  const colDate = currentLang === 'en' ? 'Date' : currentLang === 'ar' ? 'التاريخ' : 'تاریخ ثبت';

  const formatTotal = (total: string) => {
    if (currentLang === 'en') {
      return toLocaleDigits(total, 'en')
        .replace(/تومان/g, 'TOMAN')
        .replace(/ریال/g, 'IRR')
        .replace(/رایگان/g, 'Free');
    }
    if (currentLang === 'ar') {
      return toLocaleDigits(total, 'ar')
        .replace(/تومان/g, 'تومان')
        .replace(/رایگان/g, 'مجاني');
    }
    return toLocaleDigits(total, 'fa');
  };

  const courseOrders = orders.filter((o) => (o as any).itemType !== 'book');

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
              {courseOrders.length === 0 ? (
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
                courseOrders.map((ord) => (
                  <tr key={ord.id} className="hover:bg-[#FBF0EB]/50 dark:hover:bg-[#E08A63]/5 transition-colors cursor-default">
                    <td className="py-3.5 px-4 font-num tabular-nums text-[#8C827A] dark:text-[#A89F96]">{toLocaleDigits(ord.id, currentLang)}</td>
                    <td className="py-3.5 px-4 font-medium text-[#1F1A17] dark:text-[#FAF7F2]">{ord.item}</td>
                    <td className="py-3.5 px-4 font-bold text-[#B85D36] dark:text-[#E08A63] font-num tabular-nums">{formatTotal(ord.total)}</td>
                    <td className="py-3.5 px-4">
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-400 font-medium">
                        <CheckCircle2 className="w-3 h-3" />
                        <span>
                          {currentLang === 'en'
                            ? 'Enrollment Completed'
                            : currentLang === 'ar'
                            ? 'تم التسجيل بنجاح'
                            : 'ثبت‌نام تکمیل شده'}
                        </span>
                      </span>
                    </td>
                    <td className="py-3.5 px-4 font-num tabular-nums text-[#8C827A] dark:text-[#A89F96]">{toLocaleDigits(ord.date || '۱۴۰۳', currentLang)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
