'use client';

import React, { useState, useEffect, useMemo } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  Search,
  Users,
  BookOpen,
  CheckCircle2,
  Eye,
  X,
  Phone,
  Calendar,
  FileText,
} from 'lucide-react';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { apiClient } from '@/services/apiClient';
import { DiscreteTabs } from '@/components/ui/DiscreteTabs';

export function AdminOrdersTab() {
  const { orders } = useData();
  const { toLocale } = useLanguage();

  const [activeSubTab, setActiveSubTab] = useState<'students' | 'orders'>('students');
  const [searchQuery, setSearchQuery] = useState('');
  const [studentsPage, setStudentsPage] = useState(1);
  const [ordersPage, setOrdersPage] = useState(1);
  const PAGE_SIZE = 20;
  const [serverStudents, setServerStudents] = useState<any[]>([]);
  const [serverOrders, setServerOrders] = useState<any[]>([]);
  const [selectedStudent, setSelectedStudent] = useState<any | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const reduceMotion = useReducedMotion() ?? false;

  useEffect(() => {
    let mounted = true;
    const token = typeof window !== 'undefined' ? localStorage.getItem('zanjirzan_token') : null;
    if (!token) {
      setIsLoading(false);
      return;
    }

    apiClient.admin
      .getStudentsOverview()
      .then((data: any) => {
        if (!mounted || !data) return;
        if (Array.isArray(data.students)) setServerStudents(data.students);
        if (Array.isArray(data.orders)) setServerOrders(data.orders);
      })
      .catch((err: any) => {
        console.warn('Failed to load students overview:', err?.message || err);
      })
      .finally(() => {
        if (mounted) setIsLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, []);

  const mergedOrders = useMemo(() => {
    if (serverOrders.length > 0) {
      return serverOrders.map((o: any) => ({
        id: o.order_id || o.id,
        customer: o.customer_name || o.recipient_name || 'دانشجوی حیات',
        phone: o.customer_phone || o.recipient_phone || '—',
        item:
          Array.isArray(o.items) && o.items.length > 0
            ? o.items.map((i: any) => i.title).join('، ')
            : 'ثبت‌نام دوره آموزشی',
        total: o.total_amount === 0 ? 'رایگان' : `${Number(o.total_amount || 0).toLocaleString('fa-IR')} تومان`,
        date: o.created_at ? new Date(o.created_at).toLocaleDateString('fa-IR') : '۱۴۰۳',
        status: o.status === 'paid' || o.status === 'completed' ? 'تکمیل شده' : 'ثبت شده',
      }));
    }
    return orders.filter((o) => (o as any).itemType !== 'book').map((o) => ({
      id: o.id,
      customer: o.customer,
      phone: o.phone,
      item: o.item,
      total: o.total,
      date: o.date,
      status: o.status,
    }));
  }, [serverOrders, orders]);

  const filteredStudents = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return serverStudents;
    return serverStudents.filter(
      (s) =>
        (s.full_name || '').toLowerCase().includes(q) ||
        (s.phone || '').includes(q) ||
        (s.enrolled_courses || []).some((c: any) => (c.course_title || '').toLowerCase().includes(q))
    );
  }, [serverStudents, searchQuery]);

  const filteredOrders = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return mergedOrders;
    return mergedOrders.filter(
      (o) =>
        (o.customer || '').toLowerCase().includes(q) ||
        (o.phone || '').includes(q) ||
        (o.id || '').toLowerCase().includes(q) ||
        (o.item || '').toLowerCase().includes(q)
    );
  }, [mergedOrders, searchQuery]);

  useEffect(() => {
    setStudentsPage(1);
    setOrdersPage(1);
  }, [searchQuery, activeSubTab]);

  const studentsTotalPages = Math.max(1, Math.ceil(filteredStudents.length / PAGE_SIZE));
  const ordersTotalPages = Math.max(1, Math.ceil(filteredOrders.length / PAGE_SIZE));
  const pagedStudents = useMemo(
    () => filteredStudents.slice((studentsPage - 1) * PAGE_SIZE, studentsPage * PAGE_SIZE),
    [filteredStudents, studentsPage]
  );
  const pagedOrders = useMemo(
    () => filteredOrders.slice((ordersPage - 1) * PAGE_SIZE, ordersPage * PAGE_SIZE),
    [filteredOrders, ordersPage]
  );

  return (
    <div className="space-y-6 text-start" dir="rtl">
      {/* Header & Sub-navigation */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2] flex items-center gap-2">
            <Users className="w-5 h-5 text-[#B85D36] dark:text-[#E08A63]" />
            <span>بانک اطلاعاتی دانشجویان و سوابق ثبت‌نام دوره‌ها</span>
          </h2>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-1">
            مشاهده پرونده هر دانشجو، تعداد دوره‌های ثبت‌نام‌شده، درصد پیشرفت جلسات و فاکتورها
          </p>
        </div>

        <DiscreteTabs
          items={[
            { id: 'students', label: `پروفایل دانشجویان (${toLocale(serverStudents.length)})`, icon: Users },
            { id: 'orders', label: `فاکتورها و ثبت‌نام‌ها (${toLocale(mergedOrders.length)})`, icon: FileText },
          ]}
          value={activeSubTab}
          onChange={(id) => setActiveSubTab(id as 'students' | 'orders')}
          ariaLabel="بخش‌های دانشجویان و فاکتورها"
        />
      </div>

      {/* Search Bar */}
      <div className="relative">
        <Search className="w-4 h-4 text-[#8C827A] absolute start-4 top-1/2 -translate-y-1/2" />
        <input
          type="text"
          aria-label="جستجو در دانشجویان و فاکتورها"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="جستجو بر اساس نام دانشجو، شماره موبایل، عنوان دوره یا شماره فاکتور..."
          className="w-full ps-11 pe-4 py-3 rounded-[16px] surface-card text-xs outline-none focus:border-[#B85D36] transition-colors"
        />
      </div>

      <AnimatePresence mode="wait">
      {/* SubTab 1: Students Directory & Analytics CRM */}
      {activeSubTab === 'students' && (
        <motion.div
          key="orders-subtab-students"
          initial={reduceMotion ? false : { opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={reduceMotion ? undefined : { opacity: 0, y: -4 }}
          transition={{ duration: reduceMotion ? 0 : 0.18, ease: [0.16, 1, 0.3, 1] }}
          className="surface-card rounded-[20px] overflow-hidden"
        >
          {/* Mobile & Tablet Card Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 p-4 lg:hidden">
            {pagedStudents.length === 0 ? (
              <div className="col-span-full py-10 text-center text-zinc-400 text-xs">
                {isLoading ? 'در حال بارگذاری اطلاعات دانشجویان...' : 'هیچ دانشجویی با این مشخصات یافت نشد.'}
              </div>
            ) : (
              pagedStudents.map((stu) => (
                <div
                  key={`card-stu-${stu.id}`}
                  className="rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5]/70 dark:bg-[#141210]/70 p-3.5 flex flex-col gap-2.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="font-bold text-zinc-900 dark:text-zinc-100 text-sm truncate">
                      {stu.full_name}
                      {stu.role === 'admin' && (
                        <span className="ms-1.5 px-2 py-0.5 text-[10px] rounded-full bg-[#B85D36]/10 text-[#B85D36] font-bold">
                          مدیر
                        </span>
                      )}
                    </div>
                    <span className="font-mono tabular-nums text-[11px] text-zinc-500 shrink-0" dir="ltr">
                      {stu.phone}
                    </span>
                  </div>
                  <p className="text-[11px] text-zinc-600 dark:text-zinc-400 line-clamp-1">
                    {(stu.enrolled_courses || []).length > 0
                      ? stu.enrolled_courses.map((c: any) => c.course_title).join('، ')
                      : 'بدون دوره فعال'}
                  </p>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#E6DFD5]/70 dark:border-[#2A2622]">
                    <div className="flex items-center gap-2 text-[11px]">
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md font-medium bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63]">
                        <BookOpen className="w-3 h-3" />
                        <span>{toLocale(stu.enrolled_courses_count || 0)} دوره</span>
                      </span>
                      <span className="font-num font-semibold text-zinc-700 dark:text-zinc-300">
                        {stu.total_spent > 0
                          ? `${Number(stu.total_spent).toLocaleString('fa-IR')} تومان`
                          : 'رایگان'}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedStudent(stu)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-bold bg-[#B85D36]/10 hover:bg-[#B85D36]/20 text-[#B85D36] dark:text-[#E08A63] transition cursor-pointer"
                    >
                      <Eye className="w-3 h-3" />
                      <span>پرونده</span>
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          {/* Desktop Table */}
          <div className="hidden lg:block overflow-x-auto">
            <table className="w-full min-w-[820px] text-start text-xs">
              <thead className="bg-[#F7F4EF]/70 dark:bg-[#141210]/60 text-[#6E655F] dark:text-[#A89F96] border-b border-[#E6DFD5]/80 dark:border-[#2A2622]">
                <tr>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">نام دانشجو</th>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">شماره تماس</th>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">تعداد دوره‌های ثبت‌نامی</th>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start min-w-[200px]">آخرین دوره‌های فعال</th>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">مجموع تراکنش‌ها</th>
                  <th scope="col" className="py-3.5 px-4 font-medium text-center whitespace-nowrap">پرونده و آمار</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
                {pagedStudents.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-10 text-center text-zinc-400 text-xs">
                      {isLoading ? 'در حال بارگذاری اطلاعات دانشجویان...' : 'هیچ دانشجویی با این مشخصات یافت نشد.'}
                    </td>
                  </tr>
                ) : (
                  pagedStudents.map((stu) => (
                    <tr
                      key={stu.id}
                      className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40 transition-colors"
                    >
                      <td className="py-3.5 px-4 font-bold text-zinc-900 dark:text-zinc-100 whitespace-nowrap">
                        {stu.full_name}
                        {stu.role === 'admin' && (
                          <span className="ms-2 px-2 py-0.5 text-[10px] rounded-full bg-[#B85D36]/10 text-[#B85D36] font-bold">
                            مدیر
                          </span>
                        )}
                      </td>
                      <td className="py-3.5 px-4 font-mono tabular-nums text-zinc-600 dark:text-zinc-400 whitespace-nowrap">
                        <bdi dir="ltr">{stu.phone}</bdi>
                      </td>
                      <td className="py-3.5 px-4 whitespace-nowrap">
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-medium bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63] whitespace-nowrap">
                          <BookOpen className="w-3.5 h-3.5" />
                          <span>{toLocale(stu.enrolled_courses_count || 0)} دوره</span>
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-xs text-zinc-600 dark:text-zinc-400 max-w-xs truncate">
                        {(stu.enrolled_courses || []).length > 0
                          ? stu.enrolled_courses.map((c: any) => c.course_title).join('، ')
                          : 'بدون دوره فعال'}
                      </td>
                      <td className="py-3.5 px-4 font-num tabular-nums text-xs font-semibold text-zinc-700 dark:text-zinc-300 whitespace-nowrap">
                        {stu.total_spent > 0
                          ? `${Number(stu.total_spent).toLocaleString('fa-IR')} تومان`
                          : 'رایگان (وقف علمی)'}
                      </td>
                      <td className="py-3.5 px-4 text-center whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => setSelectedStudent(stu)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold bg-[#B85D36]/10 hover:bg-[#B85D36]/20 text-[#B85D36] dark:text-[#E08A63] transition-all active:scale-95 cursor-pointer whitespace-nowrap"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>مشاهده پرونده</span>
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {filteredStudents.length > PAGE_SIZE && (
            <div className="flex items-center justify-between px-4 py-3 border-t border-[#E6DFD5]/70 dark:border-[#2A2622] text-xs text-[#6E655F] dark:text-[#A89F96]">
              <span className="font-num">
                صفحه {toLocale(studentsPage)} از {toLocale(studentsTotalPages)} ({toLocale(filteredStudents.length)} دانشجو)
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={studentsPage <= 1}
                  onClick={() => setStudentsPage((p) => Math.max(1, p - 1))}
                  className="px-3 py-1.5 rounded-lg border border-[#E6DFD5] dark:border-[#2A2622] disabled:opacity-40 hover:border-[#B85D36] transition cursor-pointer"
                >
                  قبلی
                </button>
                <button
                  type="button"
                  disabled={studentsPage >= studentsTotalPages}
                  onClick={() => setStudentsPage((p) => Math.min(studentsTotalPages, p + 1))}
                  className="px-3 py-1.5 rounded-lg border border-[#E6DFD5] dark:border-[#2A2622] disabled:opacity-40 hover:border-[#B85D36] transition cursor-pointer"
                >
                  بعدی
                </button>
              </div>
            </div>
          )}
        </motion.div>
      )}

      {/* SubTab 2: Course Orders & Invoices */}
      {activeSubTab === 'orders' && (
        <motion.div
          key="orders-subtab-orders"
          initial={reduceMotion ? false : { opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={reduceMotion ? undefined : { opacity: 0, y: -4 }}
          transition={{ duration: reduceMotion ? 0 : 0.18, ease: [0.16, 1, 0.3, 1] }}
          className="surface-card rounded-[20px] overflow-hidden"
        >
          {/* Mobile & Tablet Card Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 p-4 lg:hidden">
            {pagedOrders.length === 0 ? (
              <div className="col-span-full py-10 text-center text-zinc-400 text-xs">
                هنوز فاکتور یا ثبت‌نام جدیدی ثبت نشده است.
              </div>
            ) : (
              pagedOrders.map((ord: any) => (
                <div
                  key={`card-ord-${ord.id}`}
                  className="rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5]/70 dark:bg-[#141210]/70 p-3.5 flex flex-col gap-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-zinc-900 dark:text-zinc-100 text-sm truncate">
                      {ord.customer}
                    </span>
                    <span className="font-mono text-[11px] text-zinc-500 shrink-0" dir="ltr">
                      {ord.id}
                    </span>
                  </div>
                  <p className="text-xs text-zinc-700 dark:text-zinc-300 line-clamp-1">{ord.item}</p>
                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-[#E6DFD5]/70 dark:border-[#2A2622] text-[11px]">
                    <span className="font-num font-bold text-[#B85D36]">{ord.total}</span>
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md font-bold bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63]">
                      <CheckCircle2 className="w-3 h-3" />
                      <span>{ord.status}</span>
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>

          {/* Desktop Table */}
          <div className="hidden lg:block overflow-x-auto">
            <table className="w-full min-w-[820px] text-start text-xs">
              <thead className="bg-[#F7F4EF]/70 dark:bg-[#141210]/60 text-[#6E655F] dark:text-[#A89F96] border-b border-[#E6DFD5]/80 dark:border-[#2A2622]">
                <tr>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">شماره فاکتور</th>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">نام دانشجو</th>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">شماره موبایل</th>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start min-w-[200px]">دوره ثبت‌نام‌شده</th>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">مبلغ</th>
                  <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">وضعیت</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
                {pagedOrders.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-10 text-center text-zinc-400 text-xs">
                      هنوز فاکتور یا ثبت‌نام جدیدی ثبت نشده است.
                    </td>
                  </tr>
                ) : (
                  pagedOrders.map((ord: any) => (
                    <tr key={ord.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40 transition">
                      <td className="py-3.5 px-4 font-mono tabular-nums text-zinc-500 whitespace-nowrap">
                        <bdi dir="ltr">{ord.id}</bdi>
                      </td>
                      <td className="py-3.5 px-4 font-bold text-zinc-900 dark:text-zinc-100 whitespace-nowrap">
                        {ord.customer}
                      </td>
                      <td className="py-3.5 px-4 font-mono tabular-nums text-zinc-600 dark:text-zinc-400 whitespace-nowrap">
                        <bdi dir="ltr">{ord.phone}</bdi>
                      </td>
                      <td className="py-3.5 px-4 text-zinc-700 dark:text-zinc-300 max-w-xs truncate">
                        {ord.item}
                      </td>
                      <td className="py-3.5 px-4 font-num tabular-nums font-bold text-[#B85D36] whitespace-nowrap">
                        {ord.total}
                      </td>
                      <td className="py-3.5 px-4 whitespace-nowrap">
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] font-bold bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63] whitespace-nowrap">
                          <CheckCircle2 className="w-3 h-3" />
                          <span>{ord.status}</span>
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {filteredOrders.length > PAGE_SIZE && (
            <div className="flex items-center justify-between px-4 py-3 border-t border-[#E6DFD5]/70 dark:border-[#2A2622] text-xs text-[#6E655F] dark:text-[#A89F96]">
              <span className="font-num">
                صفحه {toLocale(ordersPage)} از {toLocale(ordersTotalPages)} ({toLocale(filteredOrders.length)} فاکتور)
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={ordersPage <= 1}
                  onClick={() => setOrdersPage((p) => Math.max(1, p - 1))}
                  className="px-3 py-1.5 rounded-lg border border-[#E6DFD5] dark:border-[#2A2622] disabled:opacity-40 hover:border-[#B85D36] transition cursor-pointer"
                >
                  قبلی
                </button>
                <button
                  type="button"
                  disabled={ordersPage >= ordersTotalPages}
                  onClick={() => setOrdersPage((p) => Math.min(ordersTotalPages, p + 1))}
                  className="px-3 py-1.5 rounded-lg border border-[#E6DFD5] dark:border-[#2A2622] disabled:opacity-40 hover:border-[#B85D36] transition cursor-pointer"
                >
                  بعدی
                </button>
              </div>
            </div>
          )}
        </motion.div>
      )}
      </AnimatePresence>

      {/* Student Profile & Course Progress Modal */}
      <AnimatePresence>
      {selectedStudent && (
        <motion.div
          key="order-student-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="order-student-modal-title"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4"
          onClick={() => setSelectedStudent(null)}
        >
          <motion.div
            key="order-student-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-2xl w-full max-h-[88vh] overflow-y-auto p-6 shadow-2xl space-y-5"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between border-b border-[#E6DFD5]/80 dark:border-[#2A2622] pb-4">
              <div>
                <span className="text-xs font-bold text-[#B85D36] dark:text-[#E08A63]">
                  پرونده آموزشی و آمار دانشجو
                </span>
                <h3 id="order-student-modal-title" className="text-lg font-bold text-[#1F1A17] dark:text-[#FAF7F2] mt-1">
                  {selectedStudent.full_name}
                </h3>
                <div className="flex items-center gap-4 text-xs text-zinc-500 mt-1.5">
                  <span className="flex items-center gap-1 font-mono" dir="ltr">
                    <Phone className="w-3.5 h-3.5" />
                    {selectedStudent.phone}
                  </span>
                  {selectedStudent.created_at && (
                    <span className="flex items-center gap-1">
                      <Calendar className="w-3.5 h-3.5" />
                      تاریخ عضویت: {new Date(selectedStudent.created_at).toLocaleDateString('fa-IR')}
                    </span>
                  )}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setSelectedStudent(null)}
                className="w-8 h-8 rounded-xl text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 flex items-center justify-center transition active:scale-95 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* KPI Summary Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800">
                <span className="text-[11px] text-zinc-500 block">دوره‌های ثبت‌نامی</span>
                <span className="text-base font-extrabold text-zinc-900 dark:text-zinc-100 font-num mt-1 block">
                  {toLocale(selectedStudent.enrolled_courses_count || 0)} دوره
                </span>
              </div>
              <div className="p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800">
                <span className="text-[11px] text-zinc-500 block">تعداد سفارش‌ها</span>
                <span className="text-base font-extrabold text-zinc-900 dark:text-zinc-100 font-num mt-1 block">
                  {toLocale(selectedStudent.orders_count || 0)} سفارش
                </span>
              </div>
              <div className="p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800">
                <span className="text-[11px] text-zinc-500 block">مجموع پرداختی</span>
                <span className="text-sm font-extrabold text-[#B85D36] dark:text-[#E08A63] font-num mt-1.5 block">
                  {selectedStudent.total_spent > 0
                    ? `${Number(selectedStudent.total_spent).toLocaleString('fa-IR')} تومان`
                    : 'رایگان (وقف علمی)'}
                </span>
              </div>
            </div>

            {/* Enrolled Courses List */}
            <div>
              <h4 className="text-xs font-bold text-zinc-800 dark:text-zinc-200 mb-3 flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-[#B85D36]" />
                <span>دوره‌های ثبت‌نام‌شده و میزان پیشرفت</span>
              </h4>
              {(selectedStudent.enrolled_courses || []).length === 0 ? (
                <p className="text-xs text-zinc-400 py-6 text-center bg-zinc-50 dark:bg-zinc-900 rounded-2xl border border-zinc-200 dark:border-zinc-800">
                  این دانشجو هنوز در هیچ دوره‌ای ثبت‌نام نکرده است.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {selectedStudent.enrolled_courses.map((ec: any) => (
                    <div
                      key={ec.course_id}
                      className="p-3.5 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 flex items-center justify-between gap-4 text-xs"
                    >
                      <div className="min-w-0">
                        <p className="font-bold text-zinc-900 dark:text-zinc-100 truncate">
                          {ec.course_title}
                        </p>
                        {ec.enrolled_at && (
                          <span className="text-[11px] text-zinc-400 block mt-0.5">
                            تاریخ ثبت‌نام: {new Date(ec.enrolled_at).toLocaleDateString('fa-IR')}
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-3 min-w-[120px] shrink-0">
                        <div className="w-20 h-2 bg-zinc-200 dark:bg-zinc-700 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-[#B85D36] dark:bg-[#E08A63] rounded-full transition-all duration-300"
                            style={{ width: `${Math.max(5, ec.progress_percent || 0)}%` }}
                          />
                        </div>
                        <span className="font-num font-bold text-zinc-700 dark:text-zinc-300">
                          {toLocale(ec.progress_percent || 0)}٪
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>
    </div>
  );
}
