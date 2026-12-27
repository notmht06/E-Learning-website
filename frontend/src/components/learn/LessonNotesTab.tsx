'use client';

import React, { useState, useEffect, useRef } from 'react';
import { Copy, Check, BookOpen, Edit3, Save, Printer, Sparkles, Bold, Italic, Heading, List, Quote } from 'lucide-react';
import { apiClient } from '@/services/apiClient';
import { useLanguage } from '@/context/LanguageContext';
import { triggerTactileHaptic } from '@/lib/haptics';

export interface LessonNotesTabProps {
  courseId: string;
  chapterId: number;
  courseTitle: string;
  chapterTitle: string;
}

export function LessonNotesTab({
  courseId,
  chapterId,
  courseTitle,
  chapterTitle,
}: LessonNotesTabProps) {
  const { toLocale, dict, currentLang } = useLanguage();
  const [copied, setCopied] = useState(false);
  const [personalNotes, setPersonalNotes] = useState('');
  const [isSaved, setIsSaved] = useState(false);
  const [aiSummary, setAiSummary] = useState<string | null>(null);
  const [copiedSummary, setCopiedSummary] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const serverNoteIdRef = useRef<string | null>(null);
  const syncTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const applyMarkdownFormat = (prefix: string, suffix: string = '') => {
    const el = textareaRef.current;
    if (!el) return;
    const start = el.selectionStart;
    const end = el.selectionEnd;
    const selected = personalNotes.substring(start, end);
    const before = personalNotes.substring(0, start);
    const after = personalNotes.substring(end);
    const placeholder = selected || 'متن نمونه';
    const replacement = `${prefix}${placeholder}${suffix}`;
    const nextVal = `${before}${replacement}${after}`;
    setPersonalNotes(nextVal);
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem(storageKey, nextVal);
        setIsSaved(true);
        setTimeout(() => setIsSaved(false), 2000);
      } catch (err) {
        console.debug('Failed to write notes:', err);
      }
    }
    scheduleServerNoteSync(nextVal);
    requestAnimationFrame(() => {
      el.focus();
      if (selected) {
        el.setSelectionRange(start + prefix.length, start + prefix.length + selected.length);
      } else {
        el.setSelectionRange(start + prefix.length, start + prefix.length + placeholder.length);
      }
    });
  };

  useEffect(() => {
    let isMounted = true;
    apiClient.courses
      .getChapterAiSummary(courseId, chapterId)
      .then((res) => {
        if (isMounted && res?.summary_fa) {
          setAiSummary(res.summary_fa);
        }
      })
      .catch((err) => {
        console.warn('Failed to load chapter AI summary:', err);
      });
    return () => {
      isMounted = false;
    };
  }, [courseId, chapterId]);

  const handleCopyAiSummary = () => {
    triggerTactileHaptic('tick');
    if (typeof navigator !== 'undefined' && navigator.clipboard && aiSummary) {
      navigator.clipboard.writeText(`${chapterTitle}\n\n${aiSummary}`);
      setCopiedSummary(true);
      setTimeout(() => setCopiedSummary(false), 2200);
    }
  };

  const storageKey = `zanjirzan_notes_${courseId}_${chapterId}`;

  // DB-synced personal notes helper (non-blocking debounce)
  const scheduleServerNoteSync = (content: string) => {
    if (typeof window === 'undefined' || !localStorage.getItem('zanjirzan_token')) return;
    if (syncTimerRef.current) clearTimeout(syncTimerRef.current);
    syncTimerRef.current = setTimeout(async () => {
      const trimmed = content.trim();
      if (!trimmed && !serverNoteIdRef.current) return;
      try {
        if (serverNoteIdRef.current) {
          await apiClient.notes.update(serverNoteIdRef.current, { content });
        } else {
          const created = await apiClient.notes.create(
            courseId,
            chapterId,
            chapterTitle || `یادداشت جلسه ${chapterId}`,
            content,
            0
          );
          if (created?.id) serverNoteIdRef.current = created.id;
        }
      } catch (err) {
        console.warn('Failed to sync personal note to server:', err);
      }
    }, 1000);
  };

  // Hydrate personal notes from localStorage + backend DB if authenticated
  useEffect(() => {
    let active = true;
    serverNoteIdRef.current = null;
    if (typeof window !== 'undefined') {
      try {
        const saved = localStorage.getItem(storageKey);
        setPersonalNotes(saved || '');
      } catch (err) {
        console.debug('Failed to read notes from localStorage:', err);
      }
      if (localStorage.getItem('zanjirzan_token')) {
        apiClient.notes
          .getAll(courseId)
          .then((list) => {
            if (!active || !Array.isArray(list)) return;
            const matched = list.find((n: any) => Number(n.chapter_id) === Number(chapterId));
            if (matched) {
              serverNoteIdRef.current = matched.id;
              if (matched.content && !localStorage.getItem(storageKey)) {
                setPersonalNotes(matched.content);
                localStorage.setItem(storageKey, matched.content);
              }
            }
          })
          .catch((err) => {
            console.debug('Failed to hydrate notes from backend:', err);
          });
      }
    }
    return () => {
      active = false;
      if (syncTimerRef.current) clearTimeout(syncTimerRef.current);
    };
  }, [storageKey, courseId, chapterId]);

  const handleNotesChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const val = e.target.value;
    setPersonalNotes(val);
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem(storageKey, val);
        setIsSaved(true);
        setTimeout(() => setIsSaved(false), 2000);
      } catch (err) {
        console.debug('Failed to write notes to localStorage:', err);
      }
    }
    scheduleServerNoteSync(val);
  };

  const monographContent = aiSummary || '';

  const handleCopyMonograph = () => {
    if (!monographContent) return;
    triggerTactileHaptic('tick');
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      navigator.clipboard.writeText(`${chapterTitle}\n\n${monographContent}`);
      setCopied(true);
      setTimeout(() => setCopied(false), 2200);
    }
  };

  return (
    <div className="space-y-6 text-start">
      {/* AI Session Summary Card */}
      {aiSummary && (
        <article className="p-5 sm:p-6 rounded-2xl bg-white dark:bg-[#181614] border border-[#B85D36]/30 dark:border-[#E08A63]/30 space-y-4 shadow-xs animate-in fade-in-0 duration-200">
          <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#E6DFD5] dark:border-[#22242A] pb-3">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-lg bg-[#B85D36]/10 dark:bg-[#E08A63]/10 flex items-center justify-center text-[#B85D36] dark:text-[#E08A63]">
                <Sparkles className="w-4 h-4" />
              </div>
              <div>
                <h3 className="text-xs sm:text-sm font-bold text-zinc-900 dark:text-zinc-100">
                  خلاصه تحلیلی جلسه (دستیار هوشمند)
                </h3>
                <span className="text-[10px] text-zinc-500 dark:text-zinc-400">استخراج خودکار از صوت و جزوه رسمی استاد</span>
              </div>
            </div>
            <button
              type="button"
              onClick={handleCopyAiSummary}
              className="px-2.5 py-1.5 rounded-xl border border-[#E6DFD5] dark:border-[#22242A] text-xs font-medium text-zinc-700 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] transition flex items-center gap-1.5 cursor-pointer self-start sm:self-auto"
            >
              {copiedSummary ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
              <span>{copiedSummary ? 'کپی شد' : 'کپی خلاصه'}</span>
            </button>
          </header>
          <div className="text-xs sm:text-sm text-zinc-800 dark:text-zinc-200 leading-relaxed sm:leading-loose whitespace-pre-line">
            {aiSummary}
          </div>
        </article>
      )}

      {/* Monograph Card */}
      <article className="p-5 sm:p-6 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] space-y-4 shadow-xs">
        <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#E6DFD5] dark:border-[#22242A] pb-4">
          <div className="flex items-center gap-2.5">
            <BookOpen className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#F7F4EF]">
              {dict.learn_monograph_title}
            </h3>
          </div>

          <div className="flex items-center gap-2 self-start sm:self-auto">
            {monographContent && (
            <button
              type="button"
              onClick={handleCopyMonograph}
              className="px-3 py-1.5 rounded-xl border border-[#E6DFD5] dark:border-[#22242A] text-xs font-bold text-zinc-700 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] transition flex items-center gap-1.5 cursor-pointer"
            >
              {copied ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                  <span className="text-emerald-600 dark:text-emerald-400">
                    {dict.learn_monograph_copied}
                  </span>
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5" />
                  <span>{dict.learn_monograph_copy}</span>
                </>
              )}
            </button>
            )}
          </div>
        </header>

        {/* Official Monograph Prose or Honest Empty State */}
        <div className="prose dark:prose-invert max-w-none text-xs sm:text-sm text-zinc-700 dark:text-zinc-300 leading-relaxed sm:leading-loose">
          {monographContent ? (
            <p>{monographContent}</p>
          ) : (
            <p className="text-zinc-500 dark:text-zinc-400">{dict.learn_monograph_empty}</p>
          )}
        </div>

        {/* Academic Source Citation Footnote */}
        <footer className="pt-3 border-t border-[#E6DFD5]/60 dark:border-[#22242A]/60 flex items-center justify-between text-[11px] text-zinc-400 font-mono">
          <span>{courseTitle} • {chapterTitle}</span>
          <span>{dict.scholar_name}</span>
        </footer>
      </article>

      {/* Personal Notes Scratchpad */}
      <section className="p-5 sm:p-6 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] space-y-3 shadow-xs">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Edit3 className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <h4 className="text-xs sm:text-sm font-bold text-[#1F1A17] dark:text-[#F7F4EF]">
              {dict.learn_personal_notes_title}
            </h4>
          </div>

          {isSaved && (
            <span className="text-[11px] font-mono text-[#E08A63] flex items-center gap-1">
              <Save className="w-3 h-3" />
              <span>{dict.learn_personal_notes_saved}</span>
            </span>
          )}
        </div>

        <div className="flex items-center gap-1 p-1.5 rounded-xl bg-[#F7F4EF] dark:bg-[#1F1A17] border border-[#E6DFD5] dark:border-[#22242A] select-none">
          <button
            type="button"
            title="ضخیم (**متن**)"
            onMouseDown={(e) => {
              e.preventDefault();
              applyMarkdownFormat('**', '**');
            }}
            className="p-1.5 rounded-lg text-zinc-600 dark:text-zinc-300 hover:bg-zinc-200/70 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
          >
            <Bold className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            title="مورب (*متن*)"
            onMouseDown={(e) => {
              e.preventDefault();
              applyMarkdownFormat('*', '*');
            }}
            className="p-1.5 rounded-lg text-zinc-600 dark:text-zinc-300 hover:bg-zinc-200/70 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
          >
            <Italic className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            title="تیتر (### تیتر)"
            onMouseDown={(e) => {
              e.preventDefault();
              applyMarkdownFormat('### ', '');
            }}
            className="p-1.5 rounded-lg text-zinc-600 dark:text-zinc-300 hover:bg-zinc-200/70 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
          >
            <Heading className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            title="فهرست (- مورد)"
            onMouseDown={(e) => {
              e.preventDefault();
              applyMarkdownFormat('- ', '');
            }}
            className="p-1.5 rounded-lg text-zinc-600 dark:text-zinc-300 hover:bg-zinc-200/70 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
          >
            <List className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            title="نقل‌قول (> متن)"
            onMouseDown={(e) => {
              e.preventDefault();
              applyMarkdownFormat('> ', '');
            }}
            className="p-1.5 rounded-lg text-zinc-600 dark:text-zinc-300 hover:bg-zinc-200/70 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
          >
            <Quote className="w-3.5 h-3.5" />
          </button>
        </div>

        <textarea
          ref={textareaRef}
          dir="rtl"
          style={{ unicodeBidi: 'plaintext' }}
          value={personalNotes}
          onChange={handleNotesChange}
          placeholder={
            dict.learn_personal_notes_placeholder
          }
          rows={5}
          className="w-full p-3.5 rounded-xl bg-[#F7F4EF] dark:bg-[#1F1A17] border border-[#E6DFD5] dark:border-[#22242A] text-xs text-zinc-800 dark:text-zinc-200 focus:outline-none focus:border-[#B85D36] transition placeholder:text-zinc-400 resize-y leading-relaxed font-dana"
        />
      </section>
    </div>
  );
}
