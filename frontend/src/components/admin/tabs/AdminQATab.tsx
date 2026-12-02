'use client';

import React, { useState, useEffect } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  MessageSquare,
  Search,
  CheckCircle2,
  Clock,
  Send,
  X,
  User,
  BookOpen,
} from 'lucide-react';
import { apiClient } from '@/services/apiClient';
import { useLanguage } from '@/context/LanguageContext';
import { QADiscussion } from '@/types';
import { toast } from 'sonner';
import { DiscreteTabs } from '@/components/ui/DiscreteTabs';

export function AdminQATab() {
  const { toLocale } = useLanguage();
  const [questions, setQuestions] = useState<QADiscussion[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'pending' | 'answered'>('all');
  const [selectedQuestion, setSelectedQuestion] = useState<QADiscussion | null>(null);
  const [answerText, setAnswerText] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const reduceMotion = useReducedMotion() ?? false;

  const loadQuestions = async () => {
    try {
      setLoading(true);
      const data = await apiClient.qa.getAll();
      if (Array.isArray(data)) {
        setQuestions(data);
      }
    } catch (err) {
      console.error('Failed to fetch Q&A questions:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQuestions();
  }, []);

  const filtered = questions.filter((q) => {
    const matchesSearch =
      !search ||
      q.title.includes(search) ||
      q.question_text.includes(search) ||
      q.user_name.includes(search);
    const isAnswered = Boolean(q.is_answered || q.is_resolved || q.answer_text);
    const matchesStatus =
      statusFilter === 'all' ||
      (statusFilter === 'pending' && !isAnswered) ||
      (statusFilter === 'answered' && isAnswered);
    return matchesSearch && matchesStatus;
  });

  const handleOpenAnswer = (q: QADiscussion) => {
    setSelectedQuestion(q);
    setAnswerText(q.answer_text || '');
  };

  const handleSubmitAnswer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedQuestion || !answerText.trim() || isSubmitting) return;

    try {
      setIsSubmitting(true);
      const updated = await apiClient.qa.answer(selectedQuestion.id, answerText.trim());
      toast.success('پاسخ استاد با موفقیت در تالار گفتگو منتشر شد.');
      setQuestions((prev) =>
        prev.map((item) =>
          item.id === selectedQuestion.id
            ? { ...item, ...updated, is_answered: true, is_resolved: true, answer_text: answerText.trim() }
            : item
        )
      );
      setSelectedQuestion(null);
      setAnswerText('');
    } catch (err: any) {
      console.error('Failed to submit answer:', err);
      toast.error('خطا در انتشار پاسخ در سرور.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 text-start">
      {/* Top Filter and Actions Bar */}
      <div className="surface-card rounded-[20px] p-4 sm:p-5 flex flex-col lg:flex-row items-stretch lg:items-center justify-between gap-4">
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 w-full lg:w-auto">
          <div className="relative w-full sm:w-72">
            <Search className="w-4 h-4 text-[#8C827A] absolute start-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              aria-label="جستجو در پرسش‌های شاگردان"
              placeholder="جستجو در پرسش‌های شاگردان..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full ps-9 pe-3 py-2.5 rounded-xl surface-inset border border-[#E6DFD5]/80 dark:border-[#2A2622] text-xs outline-none focus:border-[#B85D36] transition-colors"
            />
          </div>

          <DiscreteTabs
            items={[
              { id: 'all', label: 'همه پرسش‌ها', icon: MessageSquare },
              { id: 'pending', label: 'در انتظار پاسخ', icon: Clock },
              { id: 'answered', label: 'پاسخ‌داده‌شده', icon: CheckCircle2 },
            ]}
            value={statusFilter}
            onChange={(id) => setStatusFilter(id as 'all' | 'pending' | 'answered')}
            ariaLabel="فیلتر وضعیت پرسش‌ها"
          />
        </div>

        <div className="text-xs text-[#6E655F] dark:text-[#A89F96] font-num tabular-nums">
          <span>تعداد پرسش‌ها: </span>
          <span className="font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            {toLocale(filtered.length)}
          </span>
        </div>
      </div>

      {/* Questions List */}
      <div className="space-y-3">
        {loading ? (
          <div className="p-8 text-center text-xs text-[#6E655F] dark:text-[#A89F96] surface-card rounded-[20px]">
            در حال بارگذاری پرسش‌های تالار گفتگو...
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-8 text-center text-xs text-[#6E655F] dark:text-[#A89F96] surface-card rounded-[20px]">
            پرسشی یافت نشد.
          </div>
        ) : (
          filtered.map((q) => (
            <div
              key={q.id}
              className="surface-card-interactive rounded-[20px] p-5 sm:p-6 space-y-3 group"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span
                      className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] font-medium ${
                        (q.is_answered || q.is_resolved || q.answer_text)
                          ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                          : 'bg-[#B85D36]/10 text-[#B85D36] dark:bg-[#E08A63]/20 dark:text-[#E08A63]'
                      }`}
                    >
                      {(q.is_answered || q.is_resolved || q.answer_text) ? (
                        <>
                          <CheckCircle2 className="w-3 h-3" />
                          <span>پاسخ داده شد</span>
                        </>
                      ) : (
                        <>
                          <Clock className="w-3 h-3" />
                          <span>در انتظار پاسخ</span>
                        </>
                      )}
                    </span>
                    <span className="text-xs text-zinc-400 font-mono">
                      {q.created_at ? q.created_at.split('T')[0] : ''}
                    </span>
                  </div>

                  <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 group-hover:text-[#B85D36] transition-colors">
                    {q.title}
                  </h3>
                </div>

                <button
                  type="button"
                  onClick={() => handleOpenAnswer(q)}
                  className="px-3.5 py-1.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold transition active:scale-95 cursor-pointer flex items-center gap-1.5 shrink-0 shadow-xs"
                >
                  <Send className="w-3 h-3" />
                  <span>{(q.is_answered || q.is_resolved || q.answer_text) ? 'ویرایش پاسخ' : 'پاسخ استاد'}</span>
                </button>
              </div>

              <div className="p-3.5 rounded-xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-100 dark:border-zinc-800 text-xs text-zinc-700 dark:text-zinc-300 leading-relaxed">
                <div className="flex items-center gap-1.5 text-zinc-400 text-[11px] mb-1 font-medium">
                  <User className="w-3 h-3 text-[#B85D36]" />
                  <span>پرسشگر: {q.user_name}</span>
                </div>
                {q.question_text}
              </div>

              {Boolean(q.answer_text) && (
                <div className="p-3.5 rounded-xl bg-[#B85D36]/5 border border-[#B85D36]/20 text-xs text-zinc-800 dark:text-zinc-200 leading-relaxed">
                  <div className="flex items-center gap-1.5 text-[#B85D36] text-[11px] mb-1 font-bold">
                    <span>پاسخ حجت الاسلام دکتر زنجیرزن حسینی:</span>
                  </div>
                  {q.answer_text}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {/* Answer Modal */}
      <AnimatePresence>
      {selectedQuestion && (
        <motion.div
          key="qa-answer-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="qa-modal-title"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="qa-answer-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-lg w-full p-6 space-y-4 text-start shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/80 dark:border-[#2A2622] pb-3">
              <h3 id="qa-modal-title" className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                پاسخ استاد به پرسش علمی
              </h3>
              <button
                type="button"
                aria-label="بستن"
                onClick={() => setSelectedQuestion(null)}
                className="w-8 h-8 rounded-xl text-[#6E655F] dark:text-[#A89F96] hover:text-[#1F1A17] dark:hover:text-[#FAF7F2] hover:bg-[#EFECE5] dark:hover:bg-[#211E1B] flex items-center justify-center transition active:scale-95 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-3.5 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400">
              <div className="font-bold text-zinc-900 dark:text-zinc-200 mb-1">
                {selectedQuestion.title}
              </div>
              <p className="line-clamp-3 leading-relaxed">{selectedQuestion.question_text}</p>
            </div>

            <form onSubmit={handleSubmitAnswer} className="space-y-3">
              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1">
                  متن پاسخ رسمی استاد (حجت الاسلام دکتر زنجیرزن حسینی)
                </label>
                <textarea
                  rows={6}
                  value={answerText}
                  onChange={(e) => setAnswerText(e.target.value)}
                  placeholder="پاسخ برهانی و ارجاع به ابواب حکمت متعالیه و نصوص حکمی..."
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] resize-none leading-relaxed transition-colors"
                  required
                />
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-zinc-100 dark:border-zinc-800">
                <button
                  type="button"
                  onClick={() => setSelectedQuestion(null)}
                  className="px-4 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
                >
                  انصراف
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold transition active:scale-95 cursor-pointer disabled:opacity-50 shadow-xs"
                >
                  {isSubmitting ? 'در حال ثبت...' : 'انتشار پاسخ'}
                </button>
              </div>
            </form>
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>
    </div>
  );
}
