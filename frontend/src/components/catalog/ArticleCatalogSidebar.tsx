'use client';

import React from 'react';
import {
  SlidersHorizontal,
  RotateCcw,
  Check,
  BookOpen,
  Clock,
  FileText,
} from 'lucide-react';
import { CourseCategory, ScholarlyArticle, toLocaleDigits } from '@/lib/data';
import { useLanguage } from '@/context/LanguageContext';
import { triggerTactileHaptic } from '@/lib/haptics';

export interface ArticleCatalogSidebarProps {
  categories: CourseCategory[];
  selectedCategory: string;
  onSelectCategory: (cat: string) => void;
  articles: ScholarlyArticle[];
  selectedReadTime?: 'all' | 'short' | 'deep';
  onSelectReadTime?: (val: 'all' | 'short' | 'deep') => void;
  onlyQuickAbstract?: boolean;
  onToggleOnlyQuickAbstract?: (val: boolean) => void;
  onClearFilters: () => void;
  hasActiveFilters: boolean;
  className?: string;
}

export const ArticleCatalogSidebar: React.FC<ArticleCatalogSidebarProps> = ({
  categories,
  selectedCategory,
  onSelectCategory,
  articles,
  selectedReadTime = 'all',
  onSelectReadTime,
  onlyQuickAbstract = false,
  onToggleOnlyQuickAbstract,
  onClearFilters,
  hasActiveFilters,
  className = '',
}) => {
  const { currentLang, dict } = useLanguage();

  const t = {
    disciplines_title: dict.catalog_filter_disciplines_title || 'شاخه‌های علمی',
    readtime_title: 'زمان و عمق مطالعه',
    readtime_all: 'همه مقالات',
    readtime_short: 'کوتاه',
    readtime_deep: 'عمیق',
    access_title: 'دسترسی و چکیده',
    quick_abstract_only: 'فقط مقالات دارای چکیده سریع',
    clear_all: dict.catalog_filter_clear_all || 'پاک کردن فیلترها',
    all_disciplines: dict.catalog_filter_all_categories || dict.ui_all_treatises || 'همه موضوعات',
  };

  const getCategoryCount = (catName: string) => {
    return articles.filter((art) => {
      return (
        art.category === catName ||
        art.category_fa === catName ||
        categories.some(
          (cat) =>
            (cat.name === art.category || cat.name_fa === art.category || cat.slug === art.category) &&
            (cat.name === catName || cat.name_fa === catName || cat.name_en === catName || cat.name_ar === catName || cat.slug === catName)
        )
      );
    }).length;
  };

  return (
    <aside
      className={`w-full bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] rounded-2xl p-5 space-y-6 shadow-xs text-start ${className}`}
    >
      {/* Sidebar Header */}
      <div className="flex items-center justify-between pb-3 border-b border-[#E6DFD5] dark:border-[#24262D]">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
          <span className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
            {t.disciplines_title}
          </span>
        </div>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={() => {
              triggerTactileHaptic('tick');
              onClearFilters();
            }}
            className="flex items-center gap-1 text-[11px] font-mono text-[#B85D36] dark:text-[#E08A63] rounded-lg border border-transparent px-2 py-1 transition-colors duration-200 hover:border-[#B85D36]/40 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/40 dark:hover:bg-[#E08A63]/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35 cursor-pointer"
          >
            <RotateCcw className="w-3 h-3" />
            <span>{t.clear_all}</span>
          </button>
        )}
      </div>

      {/* 1. Disciplines List (شاخه‌های علمی) */}
      <div role="tablist" aria-label={t.disciplines_title} className="space-y-2">
        {/* All Subjects Item */}
        <button
          type="button"
          role="tab"
          aria-selected={selectedCategory === 'all'}
          onClick={() => {
            triggerTactileHaptic('tick');
            onSelectCategory('all');
          }}
          className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 ease-out active:scale-[0.98] cursor-pointer ${
            selectedCategory === 'all'
              ? 'bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] font-bold border border-[#B85D36]/20 dark:border-[#E08A63]/30 shadow-xs'
              : 'text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800/60 hover:text-zinc-900 dark:hover:text-zinc-100'
          }`}
        >
          <div className="flex items-center gap-2">
            <span
              className={`w-3.5 h-3.5 rounded-full border flex items-center justify-center shrink-0 ${
                selectedCategory === 'all'
                  ? 'border-[#B85D36] dark:border-[#E08A63] bg-[#B85D36] dark:bg-[#E08A63] text-white'
                  : 'border-zinc-300 dark:border-zinc-700'
              }`}
            >
              {selectedCategory === 'all' && <Check className="w-2.5 h-2.5 text-white stroke-[3]" />}
            </span>
            <span>{t.all_disciplines}</span>
          </div>
          <span className="text-[11px] font-mono opacity-60 tabular-nums">
            ({toLocaleDigits(articles.length, currentLang)})
          </span>
        </button>

        {/* Dynamic Categories */}
        {categories.map((cat) => {
          const catId = cat.name_fa || cat.name;
          const isSelected = selectedCategory === catId || selectedCategory === cat.name || selectedCategory === cat.slug;
          const count = getCategoryCount(catId);
          let label = cat.name_fa || cat.name;
          if (currentLang === 'en' && cat.name_en) label = cat.name_en;
          if (currentLang === 'ar' && cat.name_ar) label = cat.name_ar;

          return (
            <button
              key={cat.id}
              type="button"
              role="tab"
              aria-selected={isSelected}
              onClick={() => {
                triggerTactileHaptic('tick');
                onSelectCategory(catId);
              }}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 ease-out active:scale-[0.98] cursor-pointer ${
                isSelected
                  ? 'bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] font-bold border border-[#B85D36]/20 dark:border-[#E08A63]/30 shadow-xs'
                  : 'text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800/60 hover:text-zinc-900 dark:hover:text-zinc-100'
              }`}
            >
              <div className="flex items-center gap-2 truncate">
                <span
                  className={`w-3.5 h-3.5 rounded-full border flex items-center justify-center shrink-0 ${
                    isSelected
                      ? 'border-[#B85D36] dark:border-[#E08A63] bg-[#B85D36] dark:bg-[#E08A63] text-white'
                      : 'border-zinc-300 dark:border-zinc-700'
                  }`}
                >
                  {isSelected && <Check className="w-2.5 h-2.5 text-white stroke-[3]" />}
                </span>
                <span className="truncate">{label}</span>
              </div>
              <span className="text-[11px] font-mono opacity-60 shrink-0 tabular-nums">
                ({toLocaleDigits(count, currentLang)})
              </span>
            </button>
          );
        })}
      </div>

      {/* 2. Reading Time / Depth (زمان و عمق مطالعه) */}
      {onSelectReadTime && (
        <div className="pt-4 border-t border-[#E6DFD5] dark:border-[#24262D] space-y-2">
          <span className="text-xs font-bold text-zinc-900 dark:text-zinc-100 block">
            {t.readtime_title}
          </span>
          <div className="grid grid-cols-3 gap-1 p-1 bg-zinc-100 dark:bg-[#1C1E22] rounded-xl text-center text-xs">
            <button
              type="button"
              onClick={() => {
                triggerTactileHaptic('tick');
                onSelectReadTime('all');
              }}
              className={`py-1.5 rounded-lg transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 ease-out font-medium cursor-pointer active:scale-[0.97] ${
                selectedReadTime === 'all'
                  ? 'bg-white dark:bg-[#181614] text-[#B85D36] dark:text-[#E08A63] shadow-xs font-bold'
                  : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-200'
              }`}
            >
              {t.readtime_all}
            </button>
            <button
              type="button"
              onClick={() => {
                triggerTactileHaptic('tick');
                onSelectReadTime('short');
              }}
              className={`py-1.5 rounded-lg transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 ease-out font-medium cursor-pointer active:scale-[0.97] ${
                selectedReadTime === 'short'
                  ? 'bg-white dark:bg-[#181614] text-[#B85D36] dark:text-[#E08A63] shadow-xs font-bold'
                  : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-200'
              }`}
            >
              <Clock className="w-3 h-3 inline me-1" />
              {t.readtime_short}
            </button>
            <button
              type="button"
              onClick={() => {
                triggerTactileHaptic('tick');
                onSelectReadTime('deep');
              }}
              className={`py-1.5 rounded-lg transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 ease-out font-medium cursor-pointer active:scale-[0.97] ${
                selectedReadTime === 'deep'
                  ? 'bg-white dark:bg-[#181614] text-[#B85D36] dark:text-[#E08A63] shadow-xs font-bold'
                  : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-200'
              }`}
            >
              <BookOpen className="w-3 h-3 inline me-1" />
              {t.readtime_deep}
            </button>
          </div>
        </div>
      )}

      {/* 3. Quick Abstract Filter Toggle (دسترسی و چکیده) */}
      {onToggleOnlyQuickAbstract && (
        <div className="pt-4 border-t border-[#E6DFD5] dark:border-[#24262D] space-y-3">
          <span className="text-xs font-bold text-zinc-900 dark:text-zinc-100 block">
            {t.access_title}
          </span>

          <label className="flex items-center justify-between cursor-pointer group select-none">
            <div className="flex items-center gap-2">
              <FileText className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
              <span className="text-xs text-zinc-700 dark:text-zinc-300 group-hover:text-zinc-900 dark:group-hover:text-zinc-100 transition">
                {t.quick_abstract_only}
              </span>
            </div>

            <button
              type="button"
              role="switch"
              aria-checked={onlyQuickAbstract}
              aria-label={t.quick_abstract_only}
              title={t.quick_abstract_only}
              onClick={() => {
                triggerTactileHaptic('tick');
                onToggleOnlyQuickAbstract(!onlyQuickAbstract);
              }}
              className={`w-9 h-5 rounded-full transition-colors relative flex items-center p-0.5 cursor-pointer ${
                onlyQuickAbstract
                  ? 'bg-[#B85D36] dark:bg-[#E08A63]'
                  : 'bg-zinc-300 dark:bg-zinc-700'
              }`}
            >
              <span
                className={`w-4 h-4 rounded-full bg-white transition-transform ${
                  onlyQuickAbstract ? 'ltr:translate-x-4 rtl:-translate-x-4' : 'translate-x-0'
                }`}
              />
            </button>
          </label>
        </div>
      )}
    </aside>
  );
};

export default ArticleCatalogSidebar;
