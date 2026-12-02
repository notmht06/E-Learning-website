'use client';

import React, { useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  Layers,
  Plus,
  Trash2,
  X,
  Compass,
} from 'lucide-react';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { CourseCategory } from '@/lib/data';
import { UndoDeleteBar, useUndoDelete } from '@/components/ui/UndoDeleteBar';

export function AdminCategoriesTab() {
  const { categories, addCategory, deleteCategory } = useData();
  const { dict, toLocale } = useLanguage();

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [nameFa, setNameFa] = useState('');
  const [slug, setSlug] = useState('');
  const [desc, setDesc] = useState('');
  const reduceMotion = useReducedMotion() ?? false;

  const { pending, triggerDelete, undo, expire, isPending } = useUndoDelete();

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!nameFa.trim()) return;

    const newCat: CourseCategory = {
      id: `cat-${Date.now()}`,
      name: nameFa,
      name_fa: nameFa,
      name_ar: nameFa,
      name_en: slug || nameFa,
      slug: slug || `slug-${Date.now()}`,
      description: desc,
      description_fa: desc,
      description_ar: desc,
      description_en: desc,
      iconName: 'Compass',
    };

    addCategory(newCat);
    setIsModalOpen(false);
    setNameFa('');
    setSlug('');
    setDesc('');
  };

  const visibleCategories = categories.filter((c) => !isPending(c.id));

  return (
    <div className="space-y-6 text-start">
      {/* Top Header */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            {dict.admin_categories_title}
          </h2>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-1">
            {dict.admin_categories_desc}
          </p>
        </div>

        <button
          type="button"
          onClick={() => setIsModalOpen(true)}
          className="px-4 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-medium shadow-xs transition active:scale-95 flex items-center gap-2 cursor-pointer shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
        >
          <Plus className="w-4 h-4" />
          <span>{dict.admin_categories_btn_add}</span>
        </button>
      </div>

      {/* Categories Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {visibleCategories.map((cat, idx) => (
          <div
            key={cat.id}
            className="surface-card-interactive rounded-[20px] p-5 sm:p-6 flex flex-col justify-between space-y-4 group"
          >
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-num tabular-nums text-[#8C827A] dark:text-[#A89F96]">[ ۰{toLocale(idx + 1)} ]</span>
                <button
                  type="button"
                  onClick={() =>
                    triggerDelete({
                      id: cat.id,
                      title: cat.name_fa || cat.name || 'دسته‌بندی',
                      onCommit: () => deleteCategory(cat.id),
                    })
                  }
                  className="p-1.5 rounded-lg text-[#8C827A] hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition active:scale-95 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500/40"
                  title="حذف دسته‌بندی"
                  aria-label={`حذف ${cat.name_fa}`}
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>

              <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] group-hover:text-[#B85D36] dark:group-hover:text-[#E08A63] transition-colors">
                {cat.name_fa}
              </h3>
              <p className="text-xs text-[#6E655F] dark:text-[#A89F96] line-clamp-2 leading-relaxed">
                {cat.description_fa || dict.admin_categories_default_desc}
              </p>
            </div>

            <div className="pt-3 border-t border-[#E6DFD5]/60 dark:border-[#2A2622] flex items-center justify-between text-[11px] font-mono text-[#8C827A] dark:text-[#A89F96]">
              <span className="truncate max-w-[120px]">SLUG: {cat.slug}</span>
              <span className="text-[#B85D36] dark:text-[#E08A63] font-bold">{dict.admin_categories_badge_active}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Add Modal */}
      <AnimatePresence>
      {isModalOpen && (
        <motion.div
          key="add-category-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="add-category-modal-title"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="add-category-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-md w-full p-6 space-y-4 text-start shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/60 dark:border-[#2A2622] pb-3">
              <h3 id="add-category-modal-title" className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                {dict.admin_categories_modal_title}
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
                  {dict.admin_categories_field_name}
                </label>
                <input
                  type="text"
                  placeholder="مثلاً: کلام استدلالی"
                  value={nameFa}
                  onChange={(e) => setNameFa(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] transition-colors"
                  required
                />
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.admin_categories_field_slug}
                </label>
                <input
                  type="text"
                  placeholder="مثلاً: kalam"
                  value={slug}
                  onChange={(e) => setSlug(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs font-mono outline-none focus:border-[#B85D36] transition-colors"
                  required
                />
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.admin_categories_field_desc}
                </label>
                <textarea
                  rows={3}
                  placeholder="کشف المراد، تجرید الاعتقاد و متون پایه..."
                  value={desc}
                  onChange={(e) => setDesc(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] resize-none leading-relaxed transition-colors"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-zinc-100 dark:border-zinc-800">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
                >
                  {dict.admin_categories_btn_cancel}
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold transition active:scale-95 cursor-pointer shadow-xs"
                >
                  {dict.admin_categories_btn_submit}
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
