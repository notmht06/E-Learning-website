'use client';

import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  ClipboardCheck,
  Plus,
  Trash2,
  CheckCircle2,
  Save,
  RotateCcw,
  X,
  Loader2,
} from 'lucide-react';
import { apiClient } from '@/services/apiClient';
import { toast } from 'sonner';
import { ThemedSelect } from '@/components/ui/ThemedSelect';

interface QuizQuestionDraft {
  id: string;
  question: string;
  options: string[];
  correct_index: number;
  explanation: string;
}

interface ChapterQuizBuilderModalProps {
  isOpen: boolean;
  courseId: string;
  chapterId: number;
  chapterTitle: string;
  onClose: () => void;
}

export function ChapterQuizBuilderModal({
  isOpen,
  courseId,
  chapterId,
  chapterTitle,
  onClose,
}: ChapterQuizBuilderModalProps) {
  const reduceMotion = useReducedMotion() ?? false;
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isResetting, setIsResetting] = useState(false);
  const [isCustom, setIsCustom] = useState(false);
  const [title, setTitle] = useState('');
  const [passThreshold, setPassThreshold] = useState(70);
  const [questions, setQuestions] = useState<QuizQuestionDraft[]>([]);

  useEffect(() => {
    if (!isOpen || !courseId || !chapterId) return;
    let active = true;
    setIsLoading(true);
    apiClient.quizzes
      .getChapterQuizAdmin(courseId, chapterId)
      .then((res) => {
        if (!active) return;
        setTitle(res.title || `آزمونک فصل: ${chapterTitle}`);
        setPassThreshold(res.pass_threshold || 70);
        setIsCustom(Boolean(res.is_custom));
        setQuestions(
          (res.questions || []).map((q, idx) => ({
            id: q.id || `q${idx + 1}`,
            question: q.question || '',
            options: Array.isArray(q.options) && q.options.length >= 2 ? q.options : ['', '', '', ''],
            correct_index: typeof q.correct_index === 'number' ? q.correct_index : 0,
            explanation: q.explanation || '',
          }))
        );
      })
      .catch((err: unknown) => {
        if (!active) return;
        const msg = err instanceof Error ? err.message : 'خطا در بارگذاری آزمونک فصل';
        toast.error(msg);
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [isOpen, courseId, chapterId, chapterTitle]);

  const handleAddQuestion = () => {
    setQuestions((prev) => [
      ...prev,
      {
        id: `q${Date.now()}`,
        question: '',
        options: ['', '', '', ''],
        correct_index: 0,
        explanation: '',
      },
    ]);
  };

  const handleRemoveQuestion = (qIndex: number) => {
    if (questions.length <= 1) {
      toast.error('حداقل یک پرسش باید در آزمونک وجود داشته باشد.');
      return;
    }
    setQuestions((prev) => prev.filter((_, idx) => idx !== qIndex));
  };

  const handleQuestionChange = (qIndex: number, field: keyof QuizQuestionDraft, val: string | number) => {
    setQuestions((prev) =>
      prev.map((q, idx) => (idx === qIndex ? { ...q, [field]: val } : q))
    );
  };

  const handleOptionChange = (qIndex: number, optIndex: number, val: string) => {
    setQuestions((prev) =>
      prev.map((q, idx) => {
        if (idx !== qIndex) return q;
        const nextOpts = [...q.options];
        nextOpts[optIndex] = val;
        return { ...q, options: nextOpts };
      })
    );
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    for (let i = 0; i < questions.length; i++) {
      const q = questions[i];
      if (!q.question.trim()) {
        toast.error(`متن پرسش شماره ${i + 1} را وارد کنید.`);
        return;
      }
      const validOpts = q.options.map((o) => o.trim()).filter(Boolean);
      if (validOpts.length < 2) {
        toast.error(`پرسش شماره ${i + 1} باید حداقل ۲ گزینه تکمیل‌شده داشته باشد.`);
        return;
      }
    }

    setIsSaving(true);
    try {
      await apiClient.quizzes.saveChapterQuizAdmin(courseId, chapterId, {
        title: title.trim() || `آزمونک ${chapterTitle}`,
        pass_threshold: passThreshold,
        questions: questions.map((q, idx) => {
          const validOpts = q.options.map((o) => o.trim()).filter(Boolean);
          const safeCorrect = Math.min(q.correct_index, Math.max(0, validOpts.length - 1));
          return {
            id: q.id || `q${idx + 1}`,
            question: q.question.trim(),
            options: validOpts,
            correct_index: safeCorrect,
            explanation: q.explanation.trim(),
          };
        }),
      });
      setIsCustom(true);
      toast.success('آزمونک اختصاصی این فصل با موفقیت ذخیره شد.');
      onClose();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'خطا در ذخیره آزمونک';
      toast.error(msg);
    } finally {
      setIsSaving(false);
    }
  };

  const handleResetDefault = async () => {
    setIsResetting(true);
    try {
      await apiClient.quizzes.resetChapterQuizAdmin(courseId, chapterId);
      const fresh = await apiClient.quizzes.getChapterQuizAdmin(courseId, chapterId);
      setTitle(fresh.title);
      setPassThreshold(fresh.pass_threshold);
      setIsCustom(false);
      setQuestions(fresh.questions);
      toast.success('آزمونک به بانک پرسش‌های پیش‌فرض بازنشانی شد.');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'خطا در بازنشانی آزمونک';
      toast.error(msg);
    } finally {
      setIsResetting(false);
    }
  };

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          key="quiz-builder-backdrop"
          role="dialog"
          aria-modal="true"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-[60] bg-black/60 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="quiz-builder-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-3xl w-full max-h-[90vh] overflow-y-auto p-5 sm:p-6 space-y-5 text-start shadow-2xl"
          >
            {/* Header */}
            <div className="flex items-start justify-between gap-3 border-b border-[#E6DFD5]/80 dark:border-[#2A2622] pb-4">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <ClipboardCheck className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                  <h3 className="text-sm sm:text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2] truncate">
                    آزمون‌ساز فصل: {chapterTitle}
                  </h3>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                      isCustom
                        ? 'bg-[#B85D36]/15 text-[#B85D36] dark:text-[#E08A63]'
                        : 'bg-zinc-100 dark:bg-zinc-800 text-zinc-500'
                    }`}
                  >
                    {isCustom ? 'سفارشی‌سازی شده' : 'بانک پیش‌فرض'}
                  </span>
                </div>
                <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-1">
                  طراحی پرسش‌های چهارگزینه‌ای و تعیین حد نصاب قبولی برای صدور خودکار گواهی‌نامه
                </p>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="w-8 h-8 rounded-xl text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 flex items-center justify-center transition active:scale-95 cursor-pointer shrink-0"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {isLoading ? (
              <div className="py-12 flex items-center justify-center gap-2 text-xs text-[#6E655F]">
                <Loader2 className="w-4 h-4 animate-spin text-[#B85D36]" />
                <span>در حال بارگذاری پرسش‌های آزمونک...</span>
              </div>
            ) : (
              <form onSubmit={handleSave} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="sm:col-span-2">
                    <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                      عنوان آزمونک
                    </label>
                    <input
                      type="text"
                      value={title}
                      onChange={(e) => setTitle(e.target.value)}
                      placeholder="مثلاً: ارزیابی مباحث اصالت وجود"
                      className="w-full px-3.5 py-2.5 rounded-xl surface-inset text-xs outline-none focus:ring-2 focus:ring-[#B85D36]/30"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                      حد نصاب قبولی
                    </label>
                    <ThemedSelect
                      value={String(passThreshold)}
                      onChange={(v) => setPassThreshold(Number(v))}
                      options={[
                        { value: '50', label: '۵۰٪ (آسان)' },
                        { value: '60', label: '۶۰٪ (متوسط)' },
                        { value: '70', label: '۷۰٪ (استاندارد)' },
                        { value: '80', label: '۸۰٪ (دقیق)' },
                        { value: '90', label: '۹۰٪ (ممتاز)' },
                      ]}
                    />
                  </div>
                </div>

                {/* Questions List */}
                <div className="space-y-4">
                  <AnimatePresence initial={false}>
                    {questions.map((q, qIdx) => (
                      <motion.div
                        key={q.id}
                        initial={reduceMotion ? false : { opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={reduceMotion ? undefined : { opacity: 0, height: 0 }}
                        transition={{ duration: reduceMotion ? 0 : 0.18 }}
                        className="p-4 rounded-2xl bg-zinc-50/90 dark:bg-zinc-900/60 border border-[#E6DFD5] dark:border-[#2A2622] space-y-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-[#B85D36] dark:text-[#E08A63] font-num">
                            پرسش شماره {qIdx + 1}
                          </span>
                          <button
                            type="button"
                            onClick={() => handleRemoveQuestion(qIdx)}
                            className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition cursor-pointer"
                            title="حذف پرسش"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>

                        <input
                          type="text"
                          value={q.question}
                          onChange={(e) => handleQuestionChange(qIdx, 'question', e.target.value)}
                          placeholder="صورت پرسش را اینجا بنویسید..."
                          className="w-full px-3.5 py-2.5 rounded-xl bg-white dark:bg-[#181614] border border-zinc-200 dark:border-zinc-800 text-xs font-medium outline-none focus:border-[#B85D36]"
                          required
                        />

                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                          {q.options.map((opt, optIdx) => {
                            const isCorrect = q.correct_index === optIdx;
                            return (
                              <div
                                key={optIdx}
                                className={`flex items-center gap-2 p-2 rounded-xl border transition-colors ${
                                  isCorrect
                                    ? 'bg-emerald-50/70 dark:bg-emerald-950/25 border-emerald-400/60 dark:border-emerald-700/60'
                                    : 'bg-white dark:bg-[#181614] border-zinc-200 dark:border-zinc-800'
                                }`}
                              >
                                <button
                                  type="button"
                                  onClick={() => handleQuestionChange(qIdx, 'correct_index', optIdx)}
                                  title="انتخاب به عنوان گزینه صحیح"
                                  className={`w-6 h-6 rounded-lg flex items-center justify-center shrink-0 cursor-pointer transition ${
                                    isCorrect
                                      ? 'bg-emerald-600 text-white'
                                      : 'bg-zinc-100 dark:bg-zinc-800 text-zinc-400 hover:text-emerald-600'
                                  }`}
                                >
                                  <CheckCircle2 className="w-3.5 h-3.5" />
                                </button>
                                <input
                                  type="text"
                                  value={opt}
                                  onChange={(e) => handleOptionChange(qIdx, optIdx, e.target.value)}
                                  placeholder={`گزینه ${optIdx + 1}`}
                                  className="flex-1 bg-transparent text-xs outline-none text-zinc-900 dark:text-zinc-100"
                                />
                              </div>
                            );
                          })}
                        </div>

                        <input
                          type="text"
                          value={q.explanation}
                          onChange={(e) => handleQuestionChange(qIdx, 'explanation', e.target.value)}
                          placeholder="توضیح تشریحی پس از پاسخ دانشجو (اختیاری)..."
                          className="w-full px-3.5 py-2 rounded-xl bg-white dark:bg-[#181614] border border-zinc-200 dark:border-zinc-800 text-[11px] outline-none focus:border-[#B85D36]"
                        />
                      </motion.div>
                    ))}
                  </AnimatePresence>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[#E6DFD5]/80 dark:border-[#2A2622]">
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={handleAddQuestion}
                      className="px-3.5 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 hover:border-[#B85D36] text-xs font-bold text-zinc-700 dark:text-zinc-200 flex items-center gap-1.5 cursor-pointer transition active:scale-95"
                    >
                      <Plus className="w-3.5 h-3.5 text-[#B85D36]" />
                      <span>افزودن پرسش</span>
                    </button>
                    {isCustom && (
                      <button
                        type="button"
                        onClick={handleResetDefault}
                        disabled={isResetting}
                        className="px-3.5 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-500 hover:text-rose-600 flex items-center gap-1.5 cursor-pointer transition active:scale-95 disabled:opacity-50"
                      >
                        <RotateCcw className="w-3.5 h-3.5" />
                        <span>{isResetting ? 'در حال بازنشانی...' : 'بازگشت به پیش‌فرض'}</span>
                      </button>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={onClose}
                      className="px-4 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
                    >
                      انصراف
                    </button>
                    <button
                      type="submit"
                      disabled={isSaving}
                      className="px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold flex items-center gap-1.5 transition active:scale-95 cursor-pointer disabled:opacity-50"
                    >
                      <Save className="w-3.5 h-3.5" />
                      <span>{isSaving ? 'در حال ذخیره...' : 'ذخیره آزمونک'}</span>
                    </button>
                  </div>
                </div>
              </form>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export default ChapterQuizBuilderModal;
