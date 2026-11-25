'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { AnimatePresence, motion } from 'motion/react';
import {
  Check,
  CheckCircle2,
  BookOpen,
  ArrowLeft,
  Clock,
  ChevronDown,
  ListTree,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { StageData, roadmapStagesData } from '@/lib/roadmapData';

export { roadmapStagesData };
export type { StageData };

export const CurriculumRoadmap: React.FC<{ compact?: boolean; stages?: StageData[] }> = ({
  compact = false,
  stages,
}) => {
  const { toLocale, dict, currentLang, localizeHref } = useLanguage();
  const [completedStages, setCompletedStages] = useState<number[]>([1]);
  const [expandedStageIds, setExpandedStageIds] = useState<string[]>(['stage-1']);
  const [selectedBranch, setSelectedBranch] = useState<'rational' | 'traditional'>('rational');

  const activeStages = stages && stages.length > 0 ? stages : roadmapStagesData;
  const filteredStages = React.useMemo(() => {
    return activeStages.filter((s) => {
      const b = s.branch || (s.category_fa === 'اصول' || s.category_fa === 'فقه' ? 'traditional' : 'rational');
      return b === selectedBranch;
    });
  }, [activeStages, selectedBranch]);

  const toggleStage = (id: string) => {
    setExpandedStageIds((prev) =>
      prev.includes(id) ? prev.filter((s) => s !== id) : [...prev, id]
    );
  };

  const getLocalizedStage = (stage: StageData) => {
    const isEn = currentLang === 'en';
    const isAr = currentLang === 'ar';
    return {
      id: stage.id,
      stepNumber: stage.stepNumber,
      title: (isEn ? stage.title_en : isAr ? stage.title_ar : stage.title_fa) || stage.title_fa || stage.title_en || '',
      subtitle: (isEn ? stage.subtitle_en : isAr ? stage.subtitle_ar : stage.subtitle_fa) || stage.subtitle_fa || stage.subtitle_en || '',
      description: (isEn ? stage.description_en : isAr ? stage.description_ar : stage.description_fa) || stage.description_fa || '',
      outcomes: (isEn ? stage.outcomes_en : isAr ? stage.outcomes_ar : stage.outcomes_fa) || stage.outcomes_fa || [],
      keyBooks: (isEn ? stage.keyBooks_en : isAr ? stage.keyBooks_ar : stage.keyBooks_fa) || stage.keyBooks_fa || [],
      sessionEstimate: (isEn ? stage.sessionEstimate_en : isAr ? stage.sessionEstimate_ar : stage.sessionEstimate_fa) || stage.sessionEstimate_fa || '',
      level: (isEn ? stage.level_en : isAr ? stage.level_ar : stage.level_fa) || stage.level_fa || '',
      category: (isEn ? stage.category_en : isAr ? stage.category_ar : stage.category_fa) || stage.category_fa || '',
      coursesList: (stage.coursesList || []).map((c) => ({
        title: (isEn ? c.title_en : isAr ? c.title_ar : c.title_fa) || c.title_fa || '',
        sessions: (isEn ? c.sessions_en : isAr ? c.sessions_ar : c.sessions_fa) || c.sessions_fa || '',
        slug: c.slug,
      })),
    };
  };

  return (
    <div className="w-full space-y-6 text-start">
      {/* 2-Way Branch Selector: Rational vs Traditional */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex items-center gap-1 p-1 bg-[#EFECE5] dark:bg-[#211E1B] rounded-xl">
          <button
            type="button"
            onClick={() => setSelectedBranch('rational')}
            className={`px-4 py-2 rounded-lg text-[13px] font-bold transition-all duration-200 cursor-pointer ${
              selectedBranch === 'rational'
                ? 'bg-white dark:bg-[#181614] text-[#B85D36] dark:text-[#E08A63] shadow-2xs'
                : 'text-[#6E655F] dark:text-[#A89F96] hover:text-[#1F1A17] dark:hover:text-white'
            }`}
          >
            سیر علوم عقلی
          </button>

          <button
            type="button"
            onClick={() => setSelectedBranch('traditional')}
            className={`px-4 py-2 rounded-lg text-[13px] font-bold transition-all duration-200 cursor-pointer ${
              selectedBranch === 'traditional'
                ? 'bg-white dark:bg-[#181614] text-[#B85D36] dark:text-[#E08A63] shadow-2xs'
                : 'text-[#6E655F] dark:text-[#A89F96] hover:text-[#1F1A17] dark:hover:text-white'
            }`}
          >
            سیر علوم نقلی
          </button>
        </div>
      </div>

      {/* Clean Quick Navigation Pill Bar (No Brackets) */}
      <div className="flex items-center gap-2 overflow-x-auto pb-2 scrollbar-none">
        {filteredStages.map((stage) => {
          const loc = getLocalizedStage(stage);
          return (
            <a
              key={stage.id}
              href={`#${stage.id}`}
              className="text-[13px] px-3.5 py-1.5 rounded-xl surface-card hover:bg-[#FBF0EB] hover:text-[#B85D36] dark:hover:text-[#E08A63] text-[#1F1A17] dark:text-zinc-300 font-semibold font-num transition shrink-0 flex items-center gap-1.5"
            >
              <span className="w-5 h-5 rounded-md bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] text-xs font-bold flex items-center justify-center">
                {toLocale(stage.stepNumber)}
              </span>
              <span>{loc.category}</span>
            </a>
          );
        })}
      </div>

      {/* Continuous Vertical Timeline Stepper */}
      <div className="relative border-s-2 border-zinc-100 dark:border-zinc-800 ms-4 sm:ms-6 ps-6 sm:ps-8 space-y-8 pt-2 pb-6">
        {filteredStages.map((rawStage) => {
          const stage = getLocalizedStage(rawStage);
          const isCompleted = completedStages.includes(rawStage.stepNumber);
          const isCurrent = rawStage.stepNumber === 2;
          const isPending = !isCompleted && !isCurrent;
          const isExpanded = expandedStageIds.includes(stage.id);

          return (
            <div
              key={stage.id}
              id={stage.id}
              className="relative group scroll-mt-24"
            >
              {/* Stepper Node on Line */}
              {isCompleted ? (
                <div
                  className="absolute -start-[41px] sm:-start-[49px] top-2 w-8 h-8 rounded-full bg-[#B85D36] text-white flex items-center justify-center shadow-xs z-10"
                  title={dict.roadmap_step_completed}
                >
                  <Check className="w-4 h-4 stroke-[2.5]" />
                </div>
              ) : isCurrent ? (
                <div
                  className="absolute -start-[41px] sm:-start-[49px] top-2 w-8 h-8 rounded-full border-2 border-[#B85D36] bg-white dark:bg-[#1F1A17] text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center text-xs font-bold font-num shadow-xs ring-4 ring-[#B85D36]/20 z-10"
                  title={dict.roadmap_step_current}
                >
                  {toLocale(String(stage.stepNumber).padStart(2, '0'))}
                </div>
              ) : (
                <div
                  className="absolute -start-[41px] sm:-start-[49px] top-2 w-8 h-8 rounded-full border-2 border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#1F1A17] text-zinc-400 dark:text-zinc-500 flex items-center justify-center text-xs font-bold font-num z-10"
                  title={dict.roadmap_step_pending}
                >
                  {toLocale(String(stage.stepNumber).padStart(2, '0'))}
                </div>
              )}

              {/* Stage Card with Accordion-based Disclosure */}
              <div className="bg-white dark:bg-[#181614] border border-zinc-200 dark:border-zinc-800 rounded-2xl p-5 sm:p-6 space-y-4 shadow-xs">
                {/* Header Summary Row */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`text-xs font-bold px-3 py-0.5 rounded border font-num ${
                          isCompleted
                            ? 'bg-[#B85D36]/10 dark:bg-[#E08A63]/60 text-[#B85D36] dark:text-[#E08A63] border-[#B85D36]/30 dark:border-[#E08A63]/30'
                            : isCurrent
                            ? 'bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] border-[#B85D36]/20'
                            : 'bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-400 border-zinc-200 dark:border-zinc-700'
                        }`}
                      >
                        {isCompleted
                          ? dict.roadmap_step_completed
                          : isCurrent
                          ? dict.roadmap_step_current
                          : dict.roadmap_step_pending}{' '}
                        • {dict.roadmap_step_prefix} {toLocale(stage.stepNumber)} {dict.reader_of} {toLocale(filteredStages.length)}
                      </span>
                      <span className="text-xs text-zinc-500 font-num flex items-center gap-1">
                        <Clock className="w-3.5 h-3.5 text-zinc-400" />
                        <span>{stage.sessionEstimate}</span>
                      </span>
                    </div>
                    <h2 className="text-xl sm:text-2xl font-bold text-zinc-900 dark:text-zinc-100 tracking-tight">
                      {stage.title}
                    </h2>
                    <p className="text-xs sm:text-sm text-zinc-500 dark:text-zinc-400">
                      {stage.subtitle}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 self-start sm:self-center shrink-0">
                    <span className="text-xs font-mono font-bold text-zinc-500 bg-zinc-100 dark:bg-zinc-800 px-3 py-1 rounded">
                      {stage.category}
                    </span>
                    <button
                      type="button"
                      onClick={() => toggleStage(stage.id)}
                      className="px-3 py-2 rounded-xl border border-zinc-200 dark:border-zinc-700 hover:border-[#B85D36]/40 dark:hover:border-[#E08A63]/40 bg-zinc-50 dark:bg-zinc-800/80 text-xs font-medium text-zinc-700 dark:text-zinc-300 transition flex items-center gap-2 cursor-pointer"
                      aria-expanded={isExpanded}
                    >
                      <span>
                        {isExpanded
                          ? dict.roadmap_collapse_details
                          : dict.roadmap_toggle_details}
                      </span>
                      <ChevronDown
                        className={`w-3.5 h-3.5 transition-transform duration-200 ${
                          isExpanded ? 'rotate-180' : ''
                        }`}
                      />
                    </button>
                  </div>
                </div>

                {/* Minimalist Animated Accordion Disclosure (No Nested Border Clutter) */}
                <AnimatePresence initial={false}>
                  {isExpanded && (
                    <motion.div
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: 'auto' }}
                      exit={{ opacity: 0, height: 0 }}
                      transition={{ duration: 0.24, ease: [0.22, 1, 0.36, 1] }}
                      className="overflow-hidden"
                    >
                      <div className="pt-4 border-t border-[#E6DFD5]/60 dark:border-[#2A2622] space-y-5">
                        <p className="text-[13px] sm:text-sm text-[#6E655F] dark:text-[#A89F96] leading-relaxed">
                          {stage.description}
                        </p>

                        {/* Clean Reference Books Pill Row */}
                        {stage.keyBooks.length > 0 && (
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-xs font-bold text-[#1F1A17] dark:text-[#FAF7F2] flex items-center gap-1.5 me-1">
                              <BookOpen className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
                              <span>{dict.roadmap_reference_books || dict.roadmap_books_title}</span>
                            </span>
                            {stage.keyBooks.map((kb, idx) => (
                              <span
                                key={idx}
                                className="px-3 py-1 rounded-xl bg-[#FBF0EB] dark:bg-[#211E1B] text-[#B85D36] dark:text-[#E08A63] text-xs font-semibold font-num"
                              >
                                {kb}
                              </span>
                            ))}
                          </div>
                        )}

                        {/* Clean Course Links */}
                        {stage.coursesList.length > 0 && (
                          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
                            {stage.coursesList.map((course, idx) => (
                              <Link
                                key={idx}
                                href={localizeHref(course.slug ? `/courses/${course.slug}` : '/courses')}
                                className="p-3.5 rounded-2xl surface-card-interactive flex items-center justify-between gap-2 group"
                              >
                            <div className="min-w-0">
                              <h3 className="text-xs font-bold text-zinc-900 dark:text-zinc-100 group-hover:text-[#B85D36] dark:group-hover:text-[#E08A63] truncate transition">
                                {course.title}
                              </h3>
                              <span className="text-[11px] text-zinc-500 font-num">
                                {course.sessions}
                              </span>
                            </div>
                            <ArrowLeft className="w-3.5 h-3.5 text-zinc-400 rtl:group-hover:-translate-x-1 ltr:group-hover:translate-x-1 rtl:rotate-0 ltr:rotate-180 transition shrink-0" />
                          </Link>
                        ))}
                      </div>
                        )}
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
