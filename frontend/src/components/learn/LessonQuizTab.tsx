'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { motion } from 'motion/react';
import { Award, CheckCircle2, XCircle, ClipboardCheck, Loader2, ArrowLeft } from 'lucide-react';
import { apiClient } from '@/services/apiClient';
import { useLanguage } from '@/context/LanguageContext';

interface QuizQuestion {
  id: string;
  question: string;
  options: string[];
}

interface QuizResultItem {
  question_id: string;
  selected_index: number;
  correct_index?: number;
  is_correct: boolean;
  explanation?: string;
}

interface LessonQuizTabProps {
  courseId: string;
  chapterId: number;
}

export function LessonQuizTab({ courseId, chapterId }: LessonQuizTabProps) {
  const { toLocale, localizeHref } = useLanguage();
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [quizTitle, setQuizTitle] = useState<string>('');
  const [passThreshold, setPassThreshold] = useState<number>(70);
  const [selectedAnswers, setSelectedAnswers] = useState<Record<number, number>>({});
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submitResult, setSubmitResult] = useState<{
    score_percent: number;
    passed: boolean;
    correct_count: number;
    total_questions: number;
    results: QuizResultItem[];
    certificate_issued: boolean;
    certificate_code?: string | null;
  } | null>(null);
  const [lastScore, setLastScore] = useState<{ score_percent: number; passed: boolean } | null>(null);

  useEffect(() => {
    let mounted = true;
    setIsLoading(true);
    setErrorMsg(null);
    setSubmitResult(null);
    setSelectedAnswers({});

    apiClient.quizzes
      .getChapterQuiz(courseId, chapterId)
      .then((res) => {
        if (!mounted) return;
        setQuestions(res.questions || []);
        if (res.title) setQuizTitle(res.title);
        if (typeof res.pass_threshold === 'number') setPassThreshold(res.pass_threshold);
        if (res.last_submission) {
          setLastScore({
            score_percent: res.last_submission.score_percent,
            passed: res.last_submission.passed,
          });
        }
      })
      .catch((err) => {
        if (!mounted) return;
        setErrorMsg(err?.message || 'برای شرکت در آزمونک پایان فصل، لطفاً وارد حساب کاربری خود شوید.');
      })
      .finally(() => {
        if (mounted) setIsLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [courseId, chapterId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (questions.length === 0) return;

    const answersArr = questions.map((_, idx) => selectedAnswers[idx] ?? -1);
    if (answersArr.some((a) => a < 0)) {
      setErrorMsg('لطفاً به همه پرسش‌های آزمونک پاسخ دهید.');
      return;
    }

    setIsSubmitting(true);
    setErrorMsg(null);
    try {
      const res = await apiClient.quizzes.submitChapterQuiz(courseId, chapterId, answersArr);
      setSubmitResult(res);
      setLastScore({ score_percent: res.score_percent, passed: res.passed });
    } catch (err: any) {
      setErrorMsg(err?.message || 'خطا در ثبت پاسخ‌های آزمونک.');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoading) {
    return (
      <div className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] rounded-2xl p-8 flex items-center justify-center gap-2 text-xs text-[#6E655F] dark:text-[#A89F96]">
        <Loader2 className="w-4 h-4 animate-spin text-[#B85D36]" />
        <span>در حال بارگذاری آزمونک پایان فصل...</span>
      </div>
    );
  }

  return (
    <div className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] rounded-2xl p-5 sm:p-6 space-y-5 text-start">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E6DFD5]/70 dark:border-[#2A2622] pb-4">
        <div className="flex items-center gap-2.5">
          <span className="w-9 h-9 rounded-xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center shrink-0">
            <ClipboardCheck className="w-4 h-4" />
          </span>
          <div>
            <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
              {quizTitle || `آزمونک ارزیابی فصل ${toLocale(chapterId)}`}
            </h3>
            <p className="text-xs text-[#6E655F] dark:text-[#A89F96]">
              با کسب حداقل {toLocale(passThreshold)}٪ نمره، قبولی این فصل ثبت می‌شود.
            </p>
          </div>
        </div>

        {lastScore && (
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold leading-none font-num ${
              lastScore.passed
                ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300'
                : 'bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300'
            }`}
          >
            {lastScore.passed ? <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> : null}
            <span>آخرین نمره: {toLocale(lastScore.score_percent)}٪</span>
          </span>
        )}
      </div>

      {errorMsg && (
        <div className="p-3.5 rounded-xl bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900/50 text-xs text-red-700 dark:text-red-300">
          {errorMsg}
        </div>
      )}

      {submitResult?.certificate_issued && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="p-4 rounded-2xl bg-[#FBF0EB] dark:bg-[#2A1E17] border border-[#B85D36]/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
        >
          <div className="flex items-start gap-3">
            <Award className="w-5 h-5 text-[#B85D36] dark:text-[#E08A63] shrink-0 mt-0.5" />
            <div className="space-y-1">
              <p className="text-xs sm:text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                تبریک! گواهی‌نامه رسمی شما صادر شد
              </p>
              <p className="text-xs text-[#6E655F] dark:text-[#D5CEC6] font-num">
                کد رهگیری گواهی‌نامه: <bdi dir="ltr" className="font-num font-bold tabular-nums">{submitResult.certificate_code}</bdi>
              </p>
            </div>
          </div>
          <Link
            href={localizeHref('/dashboard?tab=certificates')}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold leading-none shrink-0 transition"
          >
            <span>مشاهده گواهی‌نامه</span>
            <ArrowLeft className="w-3.5 h-3.5 shrink-0" />
          </Link>
        </motion.div>
      )}

      {questions.length > 0 && (
        <form onSubmit={handleSubmit} className="space-y-5">
          {questions.map((q, qIdx) => {
            const resultItem = submitResult?.results?.find((r) => r.question_id === q.id);
            return (
              <div
                key={q.id}
                className="p-4 rounded-2xl bg-[#FAF8F5] dark:bg-[#141210] border border-[#E6DFD5]/80 dark:border-[#2A2622] space-y-3"
              >
                <p className="text-xs sm:text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] leading-relaxed">
                  {toLocale(qIdx + 1)}. {q.question}
                </p>

                <div className="space-y-2">
                  {q.options.map((opt, optIdx) => {
                    const isSelected = selectedAnswers[qIdx] === optIdx;
                    const isCorrectOpt = resultItem && resultItem.correct_index !== undefined && resultItem.correct_index === optIdx;
                    const isWrongSelected =
                      resultItem && resultItem.selected_index === optIdx && !resultItem.is_correct;

                    return (
                      <label
                        key={optIdx}
                        className={`flex items-center gap-2.5 p-3 rounded-xl border text-xs cursor-pointer transition-colors ${
                          isCorrectOpt
                            ? 'bg-emerald-50 dark:bg-emerald-950/30 border-emerald-400 text-emerald-900 dark:text-emerald-200'
                            : isWrongSelected
                            ? 'bg-red-50 dark:bg-red-950/30 border-red-400 text-red-900 dark:text-red-200'
                            : isSelected
                            ? 'bg-[#FBF0EB] dark:bg-[#E08A63]/15 border-[#B85D36] text-[#1F1A17] dark:text-[#FAF7F2]'
                            : 'bg-white dark:bg-[#181614] border-[#E6DFD5] dark:border-[#2A2622] text-[#4A423C] dark:text-zinc-300 hover:border-[#B85D36]/50'
                        }`}
                      >
                        <input
                          type="radio"
                          name={`quiz-${q.id}`}
                          checked={isSelected}
                          onChange={() =>
                            setSelectedAnswers((prev) => ({ ...prev, [qIdx]: optIdx }))
                          }
                          className="accent-[#B85D36]"
                        />
                        <span className="flex-1 leading-relaxed">{opt}</span>
                        {isCorrectOpt && <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />}
                        {isWrongSelected && <XCircle className="w-4 h-4 text-red-600 shrink-0" />}
                      </label>
                    );
                  })}
                </div>

                {resultItem && resultItem.explanation && (
                  <p className="text-[11px] text-[#6E655F] dark:text-[#A89F96] pt-1 leading-relaxed">
                    <span className="font-bold text-[#B85D36] dark:text-[#E08A63]">توضیح علمی: </span>
                    {resultItem.explanation}
                  </p>
                )}
              </div>
            );
          })}

          <div className="flex items-center justify-between gap-3 pt-1">
            {submitResult ? (
              <span className="text-xs font-bold text-[#1F1A17] dark:text-[#FAF7F2] font-num">
                نتیجه: {toLocale(submitResult.correct_count)} از {toLocale(submitResult.total_questions)} پاسخ صحیح ({toLocale(submitResult.score_percent)}٪)
              </span>
            ) : (
              <span className="text-xs text-[#8C827A]">پاسخ صحیح به حداقل {toLocale(passThreshold)}٪ پرسش‌ها برای قبولی کافی است.</span>
            )}

            <button
              type="submit"
              disabled={isSubmitting}
              className="px-5 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold transition cursor-pointer disabled:opacity-60 inline-flex items-center gap-2 shrink-0"
            >
              {isSubmitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              <span>{isSubmitting ? 'در حال تصحیح...' : 'ثبت و تصحیح آزمونک'}</span>
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
