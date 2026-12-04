'use client';

import React, { useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  BookOpen,
  Plus,
  Search,
  Trash2,
  Package,
  Layers,
  X,
  Edit,
} from 'lucide-react';
import { useData, ExtendedBook } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { booksDatabase } from '@/lib/data';
import { UndoDeleteBar, useUndoDelete } from '@/components/ui/UndoDeleteBar';

export function AdminBooksTab() {
  const { books, addBook, updateBook, deleteBook } = useData();
  const { toLocale, dict } = useLanguage();

  const [search, setSearch] = useState('');
  const [isAddBookModalOpen, setIsAddBookModalOpen] = useState(false);
  const { pending, triggerDelete, undo, expire, isPending } = useUndoDelete();
  const reduceMotion = useReducedMotion() ?? false;

  // New Book State
  const [newTitle, setNewTitle] = useState('');
  const [newAuthor, setNewAuthor] = useState('حجت الاسلام دکتر زنجیرزن حسینی');
  const [newCategory, setNewCategory] = useState('حکمت متعالیه');
  const [newPrice, setNewPrice] = useState('۳۵۰,۰۰۰ تومان');
  const [newStock, setNewStock] = useState('50');
  const [newIsbn, setNewIsbn] = useState('978-600-1234-56-7');

  // Edit Book State
  const [editingBook, setEditingBook] = useState<ExtendedBook | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [editAuthor, setEditAuthor] = useState('حجت الاسلام دکتر زنجیرزن حسینی');
  const [editCategory, setEditCategory] = useState('حکمت متعالیه');
  const [editPrice, setEditPrice] = useState('۳۵۰,۰۰۰ تومان');
  const [editStock, setEditStock] = useState('50');
  const [editIsbn, setEditIsbn] = useState('978-600-1234-56-7');
  const [editPages, setEditPages] = useState('350');
  const [editPdfSample, setEditPdfSample] = useState('');
  const [editComingSoon, setEditComingSoon] = useState(false);
  const [editDesc, setEditDesc] = useState('');

  const handleOpenEditBook = (b: ExtendedBook) => {
    setEditingBook(b);
    setEditTitle(b.title_fa || '');
    setEditAuthor(b.author_fa || 'حجت الاسلام دکتر زنجیرزن حسینی');
    setEditCategory(b.subjectCategory || b.category_fa || 'حکمت متعالیه');
    setEditPrice(b.price_fa || '۳۵۰,۰۰۰ تومان');
    setEditStock(String(b.stock || 50));
    setEditIsbn(b.isbn || '978-600-1234-56-7');
    setEditPages(String(b.pageCount || b.pages_count || 350));
    setEditPdfSample(b.pdfSampleUrl || b.pdf_sample_url || '');
    setEditComingSoon(Boolean(b.is_coming_soon || b.isComingSoon));
    setEditDesc(b.desc_fa || '');
  };

  const handleSaveEditBook = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingBook || !editTitle.trim()) return;

    await updateBook(editingBook.id, {
      title_fa: editTitle,
      author_fa: editAuthor,
      subjectCategory: editCategory,
      category_fa: editCategory,
      price_fa: editPrice,
      stock: Number(editStock) || 50,
      isbn: editIsbn,
      pageCount: Number(editPages) || 350,
      pages_count: Number(editPages) || 350,
      pdfSampleUrl: editPdfSample || undefined,
      pdf_sample_url: editPdfSample || undefined,
      is_coming_soon: editComingSoon,
      isComingSoon: editComingSoon,
      desc_fa: editDesc,
    });
    setEditingBook(null);
  };

  const booksList = Object.values(books).filter((b) => {
    return !search || b.title_fa.includes(search);
  });

  const handleCreateBook = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;

    const id = `book-${Date.now()}`;
    const base = booksDatabase['book1'] || Object.values(booksDatabase)[0];
    const newBook: ExtendedBook = {
      ...base,
      id,
      title_fa: newTitle,
      title_ar: newTitle,
      title_en: newTitle,
      author_fa: newAuthor,
      author_ar: newAuthor,
      author_en: 'Hojjat al-Islam Dr. Zanjirzan Hosseini',
      formatCategory: 'کتاب چاپی (گالینگور طلاکوب)',
      subjectCategory: newCategory,
      desc_fa: `کتاب تالیف ${newAuthor} چاپ‌شده بر روی کاغذ سوئدی ۷۰ گرم بالکی.`,
      price_fa: newPrice,
      price_ar: newPrice,
      price_en: '$25.00',
      stock: Number(newStock) || 50,
      isbn: newIsbn,
      category_fa: newCategory,
      pageCount: 320,
    };

    addBook(newBook);
    setIsAddBookModalOpen(false);
    setNewTitle('');
  };

  return (
    <div className="space-y-6 text-start">
      {/* Top Filter and Actions Bar */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-[#8C827A] absolute start-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            aria-label={dict.admin_books_search_placeholder}
            placeholder={dict.admin_books_search_placeholder}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full ps-8 pe-3 py-2.5 rounded-xl surface-inset text-xs outline-none focus:ring-2 focus:ring-[#B85D36]/30 transition-all"
          />
        </div>

        <button
          type="button"
          onClick={() => setIsAddBookModalOpen(true)}
          className="w-full sm:w-auto px-4 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold shadow-xs transition active:scale-95 flex items-center justify-center gap-2 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
        >
          <Plus className="w-4 h-4" />
          <span>{dict.admin_books_btn_add}</span>
        </button>
      </div>

      {/* Books List (Responsive Cards on Mobile/Tablet + Table on Desktop) */}
      <div className="surface-card rounded-[20px] overflow-hidden">
        {/* Mobile & Tablet Card Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 p-4 lg:hidden">
          {booksList.filter((b) => !isPending(b.id)).map((book) => (
            <div
              key={`card-${book.id}`}
              className="rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5]/70 dark:bg-[#141210]/70 p-3.5 flex flex-col gap-2.5"
            >
              <div>
                <h4 className="font-bold text-zinc-900 dark:text-zinc-100 text-sm line-clamp-2 leading-snug">
                  {book.title_fa}
                </h4>
                <p className="text-[11px] text-zinc-500 mt-0.5 truncate">
                  {book.author_fa || 'حجت الاسلام دکتر زنجیرزن حسینی'}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                <span className="px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 font-num whitespace-nowrap">
                  {toLocale(book.stock || 50)} {dict.admin_books_unit_copies}
                </span>
                <span className="px-2 py-0.5 rounded bg-zinc-100/80 dark:bg-zinc-800/70 font-mono text-zinc-500 whitespace-nowrap">
                  <bdi dir="ltr" className="tabular-nums">{book.isbn || '1403-ZAN-PUB'}</bdi>
                </span>
                <span className="ms-auto font-bold text-[#B85D36] whitespace-nowrap">
                  {book.price_fa}
                </span>
              </div>
              <div className="flex items-center justify-end gap-1.5 pt-2 border-t border-[#E6DFD5]/70 dark:border-[#2A2622]">
                <button
                  type="button"
                  onClick={() => handleOpenEditBook(book)}
                  className="p-2 rounded-lg border border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] transition cursor-pointer"
                  title={dict.admin_books_btn_edit_tooltip}
                >
                  <Edit className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() =>
                    triggerDelete({
                      id: book.id,
                      title: book.title_fa,
                      onCommit: () => deleteBook(book.id),
                    })
                  }
                  className="p-2 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition active:scale-95 cursor-pointer"
                  title={dict.admin_books_btn_delete_tooltip}
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>

        {/* Desktop Table */}
        <div className="hidden lg:block overflow-x-auto">
          <table className="w-full min-w-[780px] text-xs text-start">
            <thead>
              <tr className="border-b border-[#E6DFD5]/80 dark:border-[#2A2622] text-[#6E655F] dark:text-[#A89F96] bg-[#F7F4EF]/70 dark:bg-[#141210]/60">
                <th scope="col" className="py-3.5 px-4 font-medium text-start min-w-[240px]">{dict.admin_books_th_title}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_books_th_author}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_books_th_isbn}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_books_th_stock}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_books_th_price}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_books_th_actions}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
              {booksList.filter((b) => !isPending(b.id)).map((book) => (
                <tr key={book.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40 transition">
                  <td className="py-3 px-4 font-bold text-zinc-900 dark:text-zinc-100 min-w-[240px]">
                    {book.title_fa}
                  </td>
                  <td className="py-3 px-4 text-zinc-600 dark:text-zinc-400 whitespace-nowrap">
                    {book.author_fa || 'حجت الاسلام دکتر زنجیرزن حسینی'}
                  </td>
                  <td className="py-3 px-4 font-mono text-zinc-500 whitespace-nowrap">
                    <bdi dir="ltr" className="tabular-nums">{book.isbn || '1403-ZAN-PUB'}</bdi>
                  </td>
                  <td className="py-3 px-4 font-num whitespace-nowrap">
                    <span className="px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 whitespace-nowrap">
                      {toLocale(book.stock || 50)} {dict.admin_books_unit_copies}
                    </span>
                  </td>
                  <td className="py-3 px-4 font-bold text-[#B85D36] whitespace-nowrap">
                    {book.price_fa}
                  </td>
                  <td className="py-3 px-4 whitespace-nowrap">
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handleOpenEditBook(book)}
                        className="p-1 rounded-lg text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition cursor-pointer"
                        title={dict.admin_books_btn_edit_tooltip}
                      >
                        <Edit className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          triggerDelete({
                            id: book.id,
                            title: book.title_fa,
                            onCommit: () => deleteBook(book.id),
                          })
                        }
                        className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition active:scale-95 cursor-pointer"
                        title={dict.admin_books_btn_delete_tooltip}
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add Book Modal */}
      <AnimatePresence>
      {isAddBookModalOpen && (
        <motion.div
          key="add-book-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="add-book-modal-title"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="add-book-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-lg w-full p-6 space-y-4 text-start shadow-xl"
          >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/80 dark:border-[#2A2622] pb-3">
              <h3 id="add-book-modal-title" className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                {dict.admin_books_modal_title}
              </h3>
              <button
                onClick={() => setIsAddBookModalOpen(false)}
                className="w-8 h-8 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCreateBook} className="space-y-3">
              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_title}</label>
                <input
                  type="text"
                  placeholder="مثال: کتاب برهان صدیقین"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_author}</label>
                  <input
                    type="text"
                    value={newAuthor}
                    onChange={(e) => setNewAuthor(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                    required
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_category}</label>
                  <input
                    type="text"
                    value={newCategory}
                    onChange={(e) => setNewCategory(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_price}</label>
                  <input
                    type="text"
                    value={newPrice}
                    onChange={(e) => setNewPrice(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_stock}</label>
                  <input
                    type="number"
                    value={newStock}
                    onChange={(e) => setNewStock(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_isbn}</label>
                  <input
                    type="text"
                    value={newIsbn}
                    onChange={(e) => setNewIsbn(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
              </div>

              <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-500 space-y-1">
                <span className="font-mono text-[11px] text-[#B85D36] block">{dict.admin_books_spec_label}</span>
                <p>{dict.admin_books_spec_value}</p>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsAddBookModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400"
                >
                  {dict.admin_categories_btn_cancel}
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-medium"
                >
                  {dict.admin_books_btn_submit}
                </button>
              </div>
            </form>
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>

      {/* Edit Book Modal */}
      <AnimatePresence>
      {editingBook && (
        <motion.div
          key="edit-book-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="edit-book-modal-title"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="edit-book-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-lg w-full p-6 space-y-4 text-start shadow-xl max-h-[90vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/80 dark:border-[#2A2622] pb-3">
              <h3 id="edit-book-modal-title" className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                {dict.admin_books_modal_edit_title} ({editingBook.title_fa})
              </h3>
              <button
                onClick={() => setEditingBook(null)}
                className="w-8 h-8 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveEditBook} className="space-y-3">
              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_title}</label>
                <input
                  type="text"
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_author}</label>
                  <input
                    type="text"
                    value={editAuthor}
                    onChange={(e) => setEditAuthor(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                    required
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_category}</label>
                  <input
                    type="text"
                    value={editCategory}
                    onChange={(e) => setEditCategory(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_price}</label>
                  <input
                    type="text"
                    value={editPrice}
                    onChange={(e) => setEditPrice(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_stock}</label>
                  <input
                    type="number"
                    value={editStock}
                    onChange={(e) => setEditStock(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_pages}</label>
                  <input
                    type="number"
                    value={editPages}
                    onChange={(e) => setEditPages(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_isbn}</label>
                  <input
                    type="text"
                    value={editIsbn}
                    onChange={(e) => setEditIsbn(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_pdf_sample}</label>
                  <input
                    type="text"
                    value={editPdfSample}
                    placeholder="/assets/sample.pdf"
                    onChange={(e) => setEditPdfSample(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
                  />
                </div>
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">{dict.admin_books_field_synopsis}</label>
                <textarea
                  value={editDesc}
                  rows={3}
                  onChange={(e) => setEditDesc(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] resize-none"
                />
              </div>

              <div className="flex items-center gap-2 pt-1">
                <input
                  type="checkbox"
                  id="editComingSoonCheckbox"
                  checked={editComingSoon}
                  onChange={(e) => setEditComingSoon(e.target.checked)}
                  className="w-4 h-4 rounded text-[#B85D36] focus:ring-[#B85D36]"
                />
                <label htmlFor="editComingSoonCheckbox" className="text-xs text-zinc-700 dark:text-zinc-300 cursor-pointer">
                  {dict.admin_books_field_coming_soon}
                </label>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditingBook(null)}
                  className="px-4 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400"
                >
                  {dict.admin_categories_btn_cancel}
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-medium"
                >
                  {dict.admin_books_modal_btn_edit_submit}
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
