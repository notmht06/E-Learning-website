'use client';

import React, { useState, useRef } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  FileText,
  Plus,
  Search,
  Trash2,
  Edit3,
  ExternalLink,
  X,
  Upload,
  RotateCw,
  FileUp,
} from 'lucide-react';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { ScholarlyArticle } from '@/lib/data';
import RichTextCmsEditor from '../RichTextCmsEditor';
import { UndoDeleteBar, useUndoDelete } from '@/components/ui/UndoDeleteBar';
import { FileUploadProgress, type UploadProgressItem } from '@/components/ui/FileUploadProgress';
import { ThemedSelect } from '@/components/ui/ThemedSelect';
import { apiClient } from '@/services/apiClient';

export function AdminArticlesTab() {
  const { articles, addArticle, updateArticle, deleteArticle, categories } = useData();
  const { toLocale, dict } = useLanguage();
  const reduceMotion = useReducedMotion() ?? false;

  const [search, setSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [editingArticle, setEditingArticle] = useState<ScholarlyArticle | null>(null);

  const { pending, triggerDelete, undo, expire, isPending } = useUndoDelete();

  // Form State
  const [titleFa, setTitleFa] = useState('');
  const [titleAr, setTitleAr] = useState('');
  const [titleEn, setTitleEn] = useState('');
  const [category, setCategory] = useState(categories[0]?.name_fa || 'فلسفه');
  const [author, setAuthor] = useState('حجت الاسلام دکتر زنجیرزن حسینی');
  const [abstractFa, setAbstractFa] = useState('');
  const [contentFa, setContentFa] = useState('');
  const [readTimeFa, setReadTimeFa] = useState('۱۵ دقیقه مطالعه');
  const [pdfUrl, setPdfUrl] = useState('');
  const [isUploadingPdf, setIsUploadingPdf] = useState(false);
  const [pdfUploadError, setPdfUploadError] = useState<string | null>(null);
  const [pdfUploadItem, setPdfUploadItem] = useState<UploadProgressItem | null>(null);
  const addPdfInputRef = useRef<HTMLInputElement>(null);
  const editPdfInputRef = useRef<HTMLInputElement>(null);

  const handlePdfUpload = async (file: File | undefined) => {
    if (!file) return;
    setIsUploadingPdf(true);
    setPdfUploadError(null);
    const id = `pdf-${Date.now()}`;
    const ext = file.name.split('.').pop()?.toLowerCase() || 'pdf';
    setPdfUploadItem({
      id,
      name: file.name.replace(/\.[^/.]+$/, ''),
      ext,
      bytes: file.size,
      status: 'uploading',
      progress: 5,
      mediaKind: 'document',
    });
    try {
      const res = await apiClient.admin.uploadMedia(
        file,
        (pct) => {
          setPdfUploadItem((prev) => (prev ? { ...prev, status: 'uploading', progress: pct } : prev));
        },
        true
      );
      if (res && res.file_url) {
        setPdfUrl(res.file_url);
      }
      setPdfUploadItem((prev) => (prev ? { ...prev, status: 'success', progress: 100 } : prev));
    } catch (err: any) {
      console.error('PDF upload failed:', err);
      const msg = err.message || 'خطا در بارگذاری فایل PDF';
      setPdfUploadError(msg);
      setPdfUploadItem((prev) =>
        prev ? { ...prev, status: 'error', errorMessage: msg } : prev
      );
    } finally {
      setIsUploadingPdf(false);
    }
  };

  const filteredArticles = (articles || []).filter((art) => {
    if (isPending(art.id)) return false;
    const matchesSearch =
      !search ||
      (art.title_fa && art.title_fa.includes(search)) ||
      (art.abstract_fa && art.abstract_fa.includes(search));
    const matchesCategory = selectedCategory === 'all' || art.category === selectedCategory;
    return matchesSearch && matchesCategory;
  });

  const handleOpenAdd = () => {
    setTitleFa('');
    setTitleAr('');
    setTitleEn('');
    setCategory(categories[0]?.name_fa || 'فلسفه');
    setAuthor('حجت الاسلام دکتر زنجیرزن حسینی');
    setAbstractFa('');
    setContentFa('');
    setReadTimeFa('۱۵ دقیقه مطالعه');
    setPdfUrl('');
    setIsAddModalOpen(true);
  };

  const handleOpenEdit = (art: ScholarlyArticle) => {
    setEditingArticle(art);
    setTitleFa(art.title_fa || '');
    setTitleAr(art.title_ar || '');
    setTitleEn(art.title_en || '');
    setCategory(art.category || categories[0]?.name_fa || 'فلسفه');
    setAuthor(art.author || 'حجت الاسلام دکتر زنجیرزن حسینی');
    setAbstractFa(art.abstract_fa || '');
    setContentFa(art.content_fa || '');
    setReadTimeFa(art.readTime_fa || art.readTime || '۱۵ دقیقه مطالعه');
    setPdfUrl(art.pdf_url || '');
  };

  const handleSaveAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!titleFa.trim()) return;

    const newArt: ScholarlyArticle = {
      id: `article-${Date.now()}`,
      title: titleFa,
      title_fa: titleFa,
      title_ar: titleAr || titleFa,
      title_en: titleEn || titleFa,
      readTime: readTimeFa,
      readTime_fa: readTimeFa,
      publishDate: new Date().toLocaleDateString('fa-IR'),
      publishDate_fa: new Date().toLocaleDateString('fa-IR'),
      published_at: new Date().toLocaleDateString('fa-IR'),
      abstract: abstractFa,
      abstract_fa: abstractFa,
      abstract_ar: abstractFa,
      abstract_en: abstractFa,
      content_fa: contentFa,
      category,
      category_fa: category,
      author,
      slug: `art-${Date.now()}`,
      pdf_url: pdfUrl || undefined,
    };

    await addArticle(newArt);
    setIsAddModalOpen(false);
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingArticle || !titleFa.trim()) return;

    await updateArticle(editingArticle.id, {
      title_fa: titleFa,
      title_ar: titleAr,
      title_en: titleEn,
      abstract_fa: abstractFa,
      content_fa: contentFa,
      readTime: readTimeFa,
      readTime_fa: readTimeFa,
      category,
      author,
      pdf_url: pdfUrl || undefined,
    });
    setEditingArticle(null);
  };

  return (
    <div className="space-y-6 text-start">
      {/* Top Filter and Actions Bar */}
      <div className="surface-card rounded-[20px] p-4 sm:p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex flex-col sm:flex-row items-center gap-3 w-full lg:w-auto">
          <div className="relative w-full sm:w-64">
            <Search className="w-4 h-4 text-[#8C827A] absolute start-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              aria-label="جستجو در مقالات پژوهشی"
              placeholder="جستجو در مقالات پژوهشی..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full ps-9 pe-3 py-2.5 rounded-xl surface-inset text-xs outline-none focus:ring-2 focus:ring-[#B85D36]/30 transition-all"
            />
          </div>

          <ThemedSelect
            ariaLabel="فیلتر شاخه پژوهشی"
            value={selectedCategory}
            onChange={setSelectedCategory}
            className="w-full sm:w-52"
            options={[
              { value: 'all', label: 'همه شاخه‌های پژوهشی' },
              ...categories.map((c) => ({ value: c.name_fa || '', label: c.name_fa || '' })),
            ]}
          />
        </div>

        <button
          type="button"
          onClick={handleOpenAdd}
          className="w-full lg:w-auto px-4 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold shadow-xs transition active:scale-95 flex items-center justify-center gap-2 cursor-pointer whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
        >
          <Plus className="w-4 h-4" />
          <span>افزودن مقاله پژوهشی جدید</span>
        </button>
      </div>

      {/* Articles List (Responsive Cards on Mobile/Tablet + Table on Desktop) */}
      <div className="surface-card rounded-[20px] overflow-hidden">
        {/* Mobile & Tablet Card Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 p-4 lg:hidden">
          {filteredArticles.length === 0 ? (
            <div className="col-span-full py-8 text-center text-xs text-zinc-400">
              مقاله پژوهشی با این مشخصات یافت نشد.
            </div>
          ) : (
            filteredArticles.map((art) => (
              <div
                key={`card-${art.id}`}
                className="rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5]/70 dark:bg-[#141210]/70 p-3.5 flex flex-col gap-2.5"
              >
                <div>
                  <h4 className="font-bold text-zinc-900 dark:text-zinc-100 text-sm line-clamp-2 leading-snug">
                    {art.title_fa}
                  </h4>
                  {art.abstract_fa && (
                    <p className="text-[11px] text-zinc-500 line-clamp-2 mt-1">
                      {art.abstract_fa}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                  <span className="px-2 py-0.5 rounded-md bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 font-medium whitespace-nowrap">
                    {art.category}
                  </span>
                  <span className="px-2 py-0.5 rounded-md bg-zinc-100/80 dark:bg-zinc-800/70 text-zinc-600 dark:text-zinc-400 font-num whitespace-nowrap">
                    {art.published_at || art.publishDate || 'معاصر'}
                  </span>
                  {art.pdf_url && (
                    <a
                      href={art.pdf_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[#B85D36] dark:text-[#E08A63] font-bold whitespace-nowrap ms-auto rounded-lg border border-transparent px-2 py-1 transition-colors duration-200 hover:border-[#B85D36]/40 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/40 dark:hover:bg-[#E08A63]/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      <span>دریافت PDF</span>
                    </a>
                  )}
                </div>

                <div className="flex items-center justify-between pt-2 border-t border-[#E6DFD5]/70 dark:border-[#2A2622]">
                  <span className="text-[11px] text-zinc-500 truncate">
                    {art.author || 'حجت الاسلام دکتر زنجیرزن حسینی'}
                  </span>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <button
                      type="button"
                      onClick={() => handleOpenEdit(art)}
                      className="p-2 rounded-lg border border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] transition active:scale-95 cursor-pointer"
                      title="ویرایش مقاله"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        triggerDelete({
                          id: art.id,
                          title: art.title_fa || 'مقاله پژوهشی',
                          onCommit: () => deleteArticle(art.id),
                        })
                      }
                      className="p-2 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition active:scale-95 cursor-pointer"
                      title="حذف مقاله"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Desktop Table */}
        <div className="hidden lg:block overflow-x-auto">
          <table className="w-full min-w-[820px] text-xs text-start">
            <thead>
              <tr className="border-b border-[#E6DFD5]/80 dark:border-[#2A2622] text-[#6E655F] dark:text-[#A89F96] bg-[#F7F4EF]/70 dark:bg-[#141210]/60">
                <th scope="col" className="py-3.5 px-4 font-medium text-start min-w-[260px]">عنوان مقاله</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">شاخه علمی</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">نویسنده</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">تاریخ نشر</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">نسخه PDF</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">عملیات</th>
              </tr>
            </thead>
            <motion.tbody
              key={`${selectedCategory}-${search}`}
              initial={reduceMotion ? false : { opacity: 0.4, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: reduceMotion ? 0 : 0.18, ease: [0.16, 1, 0.3, 1] }}
              className="divide-y divide-zinc-100 dark:divide-zinc-800/60"
            >
              {filteredArticles.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-zinc-400">
                    مقاله پژوهشی با این مشخصات یافت نشد.
                  </td>
                </tr>
              ) : (
                filteredArticles.map((art) => (
                  <tr key={art.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40 transition">
                    <td className="py-3 px-4 min-w-[260px]">
                      <span className="font-bold text-zinc-900 dark:text-zinc-100 block text-sm">
                        {art.title_fa}
                      </span>
                      {art.abstract_fa && (
                        <span className="text-[11px] text-zinc-500 line-clamp-1 mt-0.5">
                          {art.abstract_fa}
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 whitespace-nowrap">
                      <span className="px-2.5 py-1 rounded-lg bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 font-medium text-[11px] whitespace-nowrap">
                        {art.category}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-zinc-600 dark:text-zinc-400 font-medium whitespace-nowrap">
                      {art.author || 'حجت الاسلام دکتر زنجیرزن حسینی'}
                    </td>
                    <td className="py-3 px-4 font-num text-zinc-500 whitespace-nowrap">
                      {art.published_at || art.publishDate || 'معاصر'}
                    </td>
                    <td className="py-3 px-4 whitespace-nowrap">
                      {art.pdf_url ? (
                        <a
                          href={art.pdf_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1.5 text-[#B85D36] dark:text-[#E08A63] font-bold whitespace-nowrap rounded-lg border border-transparent px-2 py-1 transition-colors duration-200 hover:border-[#B85D36]/40 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/40 dark:hover:bg-[#E08A63]/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35"
                        >
                          <FileText className="w-3.5 h-3.5 shrink-0" />
                          <span>دریافت PDF</span>
                        </a>
                      ) : (
                        <span className="text-zinc-400">ندارد</span>
                      )}
                    </td>
                    <td className="py-3 px-4 whitespace-nowrap">
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => handleOpenEdit(art)}
                          className="p-2 rounded-lg border border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] transition active:scale-95 cursor-pointer"
                          title="ویرایش مقاله"
                        >
                          <Edit3 className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            triggerDelete({
                              id: art.id,
                              title: art.title_fa || 'مقاله پژوهشی',
                              onCommit: () => deleteArticle(art.id),
                            })
                          }
                          className="p-2 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition active:scale-95 cursor-pointer"
                          title="حذف مقاله"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </motion.tbody>
          </table>
        </div>
      </div>

      {/* Add Article Modal */}
      <AnimatePresence>
      {isAddModalOpen && (
        <motion.div
          key="add-article-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="add-article-modal-title"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="add-article-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-4xl w-full max-h-[92vh] overflow-y-auto p-6 space-y-4 text-start shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/80 dark:border-[#2A2622] pb-3">
              <h3 id="add-article-modal-title" className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                افزودن مقاله و رساله پژوهشی جدید
              </h3>
              <button
                type="button"
                onClick={() => setIsAddModalOpen(false)}
                className="w-8 h-8 rounded-xl text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 flex items-center justify-center transition active:scale-95 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveAdd} className="space-y-4">
              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  عنوان فارسی مقاله
                </label>
                <input
                  type="text"
                  placeholder="مثال: رساله در برهان امکان و وجوب"
                  value={titleFa}
                  onChange={(e) => setTitleFa(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs font-bold outline-none focus:border-[#B85D36] transition-colors"
                  required
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                    شاخه علمی
                  </label>
                  <ThemedSelect
                    value={category}
                    onChange={setCategory}
                    options={categories.map((c) => ({ value: c.name_fa || '', label: c.name_fa || '' }))}
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                    نویسنده / پژوهشگر
                  </label>
                  <input
                    type="text"
                    value={author}
                    onChange={(e) => setAuthor(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  چکیده مقاله
                </label>
                <textarea
                  rows={2}
                  value={abstractFa}
                  onChange={(e) => setAbstractFa(e.target.value)}
                  placeholder="تبیین مقدماتی مسأله و برهان اصلی..."
                  className="w-full px-3.5 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] resize-none leading-relaxed transition-colors"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300">
                    متن تفصیلی و نگارش مقاله (ویرایشگر پیشرفته CMS)
                  </label>
                  <span className="text-[11px] font-bold text-[#B85D36] dark:text-[#E08A63] bg-amber-50 dark:bg-zinc-800 px-2.5 py-0.5 rounded-full border border-amber-200 dark:border-zinc-700 font-num">
                    مدت مطالعه برآوردی: {readTimeFa}
                  </span>
                </div>
                <RichTextCmsEditor
                  value={contentFa}
                  onChange={setContentFa}
                  onAutoReadTime={setReadTimeFa}
                  placeholder="متن پژوهش، تحلیل برهانی، تصاویر و مستندات خود را اینجا درج فرمایید..."
                />
              </div>

              <div className="p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 space-y-3">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-bold text-zinc-800 dark:text-zinc-200 flex items-center gap-1.5">
                    <FileText className="w-4 h-4 text-[#B85D36]" />
                    <span>فایل PDF مقاله پژوهشی:</span>
                  </label>
                  <input
                    ref={addPdfInputRef}
                    type="file"
                    accept=".pdf,application/pdf"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      handlePdfUpload(file);
                      e.target.value = '';
                    }}
                    className="hidden"
                  />
                  <button
                    type="button"
                    onClick={() => addPdfInputRef.current?.click()}
                    disabled={isUploadingPdf}
                    className="px-3.5 py-1.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer active:scale-95 transition disabled:opacity-50 shadow-xs"
                  >
                    {isUploadingPdf ? (
                      <RotateCw className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <FileUp className="w-3.5 h-3.5" />
                    )}
                    <span>{isUploadingPdf ? 'در حال آپلود PDF...' : 'انتخاب و آپلود فایل PDF'}</span>
                  </button>
                </div>

                {pdfUploadItem && (
                  <FileUploadProgress
                    items={[pdfUploadItem]}
                    compact
                    onRemove={() => setPdfUploadItem(null)}
                  />
                )}

                {pdfUploadError && (
                  <p className="text-xs text-red-600 dark:text-red-400 font-bold">{pdfUploadError}</p>
                )}

                {pdfUrl ? (
                  <div className="flex items-center justify-between p-2.5 rounded-xl bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="px-2 py-0.5 rounded-md bg-red-500/10 text-red-600 dark:text-red-400 font-bold text-[10px] tracking-wider uppercase shrink-0">
                        PDF
                      </span>
                      <a
                        href={pdfUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs font-mono text-[#B85D36] dark:text-[#E08A63] truncate rounded-md border border-transparent px-1.5 py-0.5 transition-colors duration-200 hover:border-[#B85D36]/40 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/40 dark:hover:bg-[#E08A63]/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35"
                        title={pdfUrl}
                      >
                        {pdfUrl}
                      </a>
                    </div>
                    <button
                      type="button"
                      onClick={() => setPdfUrl('')}
                      className="p-1 rounded-lg text-zinc-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/30 transition cursor-pointer"
                      title="حذف فایل PDF"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ) : (
                  <p className="text-[11px] text-zinc-500 dark:text-zinc-400">
                    هنوز فایلی پیوست نشده است. دکمه «انتخاب و آپلود فایل PDF» را بزنید یا آدرس را دستی وارد کنید.
                  </p>
                )}

                <input
                  type="text"
                  dir="ltr"
                  placeholder="یا درج دستی آدرس فایل: /articles/burhan_wujub.pdf"
                  value={pdfUrl}
                  onChange={(e) => setPdfUrl(e.target.value)}
                  className="w-full px-3 py-1.5 rounded-xl bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 text-xs font-mono outline-none focus:border-[#B85D36] transition-colors"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-zinc-100 dark:border-zinc-800">
                <button
                  type="button"
                  onClick={() => setIsAddModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
                >
                  انصراف
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold transition active:scale-95 cursor-pointer shadow-xs"
                >
                  ثبت و انتشار مقاله
                </button>
              </div>
            </form>
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>

      {/* Edit Article Modal */}
      <AnimatePresence>
      {editingArticle && (
        <motion.div
          key="edit-article-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="edit-article-modal-title"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="edit-article-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-4xl w-full max-h-[92vh] overflow-y-auto p-6 space-y-4 text-start shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/80 dark:border-[#2A2622] pb-3">
              <h3 id="edit-article-modal-title" className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                ویرایش مقاله پژوهشی
              </h3>
              <button
                type="button"
                onClick={() => setEditingArticle(null)}
                className="w-8 h-8 rounded-xl text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 flex items-center justify-center transition active:scale-95 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveEdit} className="space-y-4">
              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  عنوان مقاله
                </label>
                <input
                  type="text"
                  value={titleFa}
                  onChange={(e) => setTitleFa(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs font-bold outline-none focus:border-[#B85D36] transition-colors"
                  required
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                    شاخه علمی
                  </label>
                  <ThemedSelect
                    value={category}
                    onChange={setCategory}
                    options={categories.map((c) => ({ value: c.name_fa || '', label: c.name_fa || '' }))}
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                    نویسنده
                  </label>
                  <input
                    type="text"
                    value={author}
                    onChange={(e) => setAuthor(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  چکیده مقاله
                </label>
                <textarea
                  rows={2}
                  value={abstractFa}
                  onChange={(e) => setAbstractFa(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] resize-none leading-relaxed transition-colors"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300">
                    متن تفصیلی و نگارش مقاله (ویرایشگر پیشرفته CMS)
                  </label>
                  <span className="text-[11px] font-bold text-[#B85D36] dark:text-[#E08A63] bg-amber-50 dark:bg-zinc-800 px-2.5 py-0.5 rounded-full border border-amber-200 dark:border-zinc-700 font-num">
                    مدت مطالعه برآوردی: {readTimeFa}
                  </span>
                </div>
                <RichTextCmsEditor
                  value={contentFa}
                  onChange={setContentFa}
                  onAutoReadTime={setReadTimeFa}
                  placeholder="متن پژوهش، تحلیل برهانی، تصاویر و مستندات خود را اینجا درج فرمایید..."
                />
              </div>

              <div className="p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 space-y-3">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-bold text-zinc-800 dark:text-zinc-200 flex items-center gap-1.5">
                    <FileText className="w-4 h-4 text-[#B85D36]" />
                    <span>فایل PDF مقاله پژوهشی:</span>
                  </label>
                  <input
                    ref={editPdfInputRef}
                    type="file"
                    accept=".pdf,application/pdf"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      handlePdfUpload(file);
                      e.target.value = '';
                    }}
                    className="hidden"
                  />
                  <button
                    type="button"
                    onClick={() => editPdfInputRef.current?.click()}
                    disabled={isUploadingPdf}
                    className="px-3.5 py-1.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer active:scale-95 transition disabled:opacity-50 shadow-xs"
                  >
                    {isUploadingPdf ? (
                      <RotateCw className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <FileUp className="w-3.5 h-3.5" />
                    )}
                    <span>{isUploadingPdf ? 'در حال آپلود PDF...' : 'انتخاب و آپلود فایل PDF'}</span>
                  </button>
                </div>

                {pdfUploadItem && (
                  <FileUploadProgress
                    items={[pdfUploadItem]}
                    compact
                    onRemove={() => setPdfUploadItem(null)}
                  />
                )}

                {pdfUploadError && (
                  <p className="text-xs text-red-600 dark:text-red-400 font-bold">{pdfUploadError}</p>
                )}

                {pdfUrl ? (
                  <div className="flex items-center justify-between p-2.5 rounded-xl bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="px-2 py-0.5 rounded-md bg-red-500/10 text-red-600 dark:text-red-400 font-bold text-[10px] tracking-wider uppercase shrink-0">
                        PDF
                      </span>
                      <a
                        href={pdfUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs font-mono text-[#B85D36] dark:text-[#E08A63] truncate rounded-md border border-transparent px-1.5 py-0.5 transition-colors duration-200 hover:border-[#B85D36]/40 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/40 dark:hover:bg-[#E08A63]/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35"
                        title={pdfUrl}
                      >
                        {pdfUrl}
                      </a>
                    </div>
                    <button
                      type="button"
                      onClick={() => setPdfUrl('')}
                      className="p-1 rounded-lg text-zinc-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/30 transition cursor-pointer"
                      title="حذف فایل PDF"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ) : (
                  <p className="text-[11px] text-zinc-500 dark:text-zinc-400">
                    هنوز فایلی پیوست نشده است. دکمه «انتخاب و آپلود فایل PDF» را بزنید یا آدرس را دستی وارد کنید.
                  </p>
                )}

                <input
                  type="text"
                  dir="ltr"
                  placeholder="یا درج دستی آدرس فایل: /articles/burhan_wujub.pdf"
                  value={pdfUrl}
                  onChange={(e) => setPdfUrl(e.target.value)}
                  className="w-full px-3 py-1.5 rounded-xl bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 text-xs font-mono outline-none focus:border-[#B85D36] transition-colors"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-zinc-100 dark:border-zinc-800">
                <button
                  type="button"
                  onClick={() => setEditingArticle(null)}
                  className="px-4 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
                >
                  انصراف
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold transition active:scale-95 cursor-pointer shadow-xs"
                >
                  ذخیره تغییرات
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
