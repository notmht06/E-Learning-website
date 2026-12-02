'use client';

import React, { useState, useEffect } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { Plus, X, Loader2 } from 'lucide-react';
import { apiClient } from '@/services/apiClient';
import { useLanguage } from '@/context/LanguageContext';
import { TarhakDeleteButton } from '@/components/ui/TarhakDeleteButton';

interface LocalNoteItem {
  id: string;
  courseTitle: string;
  title: string;
  content: string;
  date: string;
}

const getInitialNotes = (lang: string): LocalNoteItem[] => {
  if (lang === 'en') {
    return [
      {
        id: 'note-1',
        courseTitle: 'Explanation of the Four Journeys (Asfar) - Vol 1',
        title: 'Distinction between the concept and reality of existence',
        content:
          'The concept of existence by primary essential predication is the most self-evident concept, whereas the reality of existence by secondary technical predication is simple and cannot be delimited by definition.',
        date: '2024-09-11',
      },
    ];
  }
  if (lang === 'ar') {
    return [
      {
        id: 'note-1',
        courseTitle: 'شرح الأسفار الأربعة (السفر الأول)',
        title: 'التمايز بين مفهوم الوجود وحقيقته في مدخل الأسفار',
        content:
          'مفهوم الوجود بالحمل الأولي الذاتي أعرف الأشياء وبديهي، أما حقيقته بالحمل الشائع الصناعي فبسيطة ولا تُعرَّف بالحد والرسم.',
        date: '2024-09-11',
      },
    ];
  }
  return [
    {
      id: 'note-1',
      courseTitle: 'شرح اسفار اربعه (سفر اول)',
      title: 'تمایز مفهوم و حقیقت وجود در مدخل اسفار',
      content:
        'مفهوم وجود به حمل اولی ذاتی، اعرف الاشیاء و بدیهی است؛ اما حقیقت وجود به حمل شایع صناعی، غایة الغایات و بسیط است و تعریف‌پذیر نیست.',
      date: '2024-09-11',
    },
  ];
};

export function DashboardNotesTab() {
  const { dict, currentLang, toLocale } = useLanguage();
  const reduceMotion = useReducedMotion() ?? false;
  const [notes, setNotes] = useState<LocalNoteItem[]>(() => getInitialNotes(currentLang));
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newCourse, setNewCourse] = useState('course-falsafe-asfar-1');
  const [newContent, setNewContent] = useState('');

function jalaliToGregorian(jy: number, jm: number, jd: number): Date {
  const gy = jy <= 979 ? 621 : 1600;
  jy -= jy <= 979 ? 0 : 979;
  let days = (365 * jy) + (Math.floor(jy / 33) * 8) + Math.floor(((jy % 33) + 3) / 4) + 78 + jd;
  const jmDays = [0, 31, 62, 93, 124, 155, 186, 216, 246, 276, 306, 336];
  days += jmDays[jm - 1] || 0;
  let gyear = gy + 400 * Math.floor(days / 146097);
  days %= 146097;
  if (days >= 36525) {
    days--;
    gyear += 100 * Math.floor(days / 36524);
    days %= 36524;
    if (days >= 365) days++;
  }
  gyear += 4 * Math.floor(days / 1461);
  days %= 1461;
  if (days >= 366) {
    days--;
    gyear += Math.floor(days / 365);
    days %= 365;
  }
  const salA = [0, 31, ((gyear % 4 === 0 && gyear % 100 !== 0) || (gyear % 400 === 0)) ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  let gmonth = 0;
  while (gmonth < 12 && days >= salA[gmonth + 1]) {
    days -= salA[gmonth + 1];
    gmonth++;
  }
  return new Date(gyear, gmonth, days + 1);
}

function parseSolarDate(str: string): Date | null {
  if (!str) return null;
  const normalized = str
    .replace(/[۰-۹]/g, d => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))
    .replace(/[٠-٩]/g, d => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)));
  const match = normalized.match(/^(1[34]\d{2})[/-](\d{1,2})[/-](\d{1,2})/);
  if (!match) return null;
  return jalaliToGregorian(parseInt(match[1], 10), parseInt(match[2], 10), parseInt(match[3], 10));
}

  const formatNoteDate = (isoOrDateStr: string) => {
    if (!isoOrDateStr) return '';
    try {
      const solarDate = parseSolarDate(isoOrDateStr);
      const d = solarDate || new Date(isoOrDateStr);
      if (isNaN(d.getTime())) return toLocale(isoOrDateStr);
      if (currentLang === 'en') {
        return d.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
      }
      if (currentLang === 'ar') {
        return d.toLocaleDateString('ar-SA');
      }
      return d.toLocaleDateString('fa-IR');
    } catch {
      return toLocale(isoOrDateStr);
    }
  };

  useEffect(() => {
    let mounted = true;
    apiClient.notes
      .getAll()
      .then((serverNotes) => {
        if (mounted && Array.isArray(serverNotes) && serverNotes.length > 0) {
          setNotes(
            serverNotes.map((n) => ({
              id: n.id,
              courseTitle: n.course_id,
              title: n.title,
              content: n.content,
              date: n.created_at,
            }))
          );
        }
      })
      .catch((err) => { console.warn('Failed to load notes:', err); })
      .finally(() => {
        if (mounted) setIsLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, []);

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim() || !newContent.trim() || isSaving) return;

    setIsSaving(true);
    const nowIso = new Date().toISOString();
    try {
      const created = await apiClient.notes.create(newCourse, 1, newTitle.trim(), newContent.trim(), 0);
      setNotes((prev) => [
        {
          id: created.id,
          courseTitle: created.course_id,
          title: created.title,
          content: created.content,
          date: created.created_at || nowIso,
        },
        ...prev,
      ]);
    } catch (saveErr) {
      console.warn('Failed to save note via API, using local fallback:', saveErr);
      setNotes((prev) => [
        {
          id: `note-${Date.now()}`,
          courseTitle: newCourse,
          title: newTitle.trim(),
          content: newContent.trim(),
          date: nowIso,
        },
        ...prev,
      ]);
    } finally {
      setIsSaving(false);
      setIsModalOpen(false);
      setNewTitle('');
      setNewContent('');
    }
  };

  const handleDeleteNote = async (id: string) => {
    setNotes((prev) => prev.filter((n) => n.id !== id));
    try {
      await apiClient.notes.delete(id);
    } catch (delErr) {
      console.warn('Failed to delete note via API:', delErr);
    }
  };

  return (
    <div className="space-y-6 text-start">
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex items-center justify-between gap-4">
        <div>
          <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            {dict.dash_notes_header}
          </h2>
        </div>
        <button
          type="button"
          onClick={() => setIsModalOpen(true)}
          className="px-4 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold shadow-xs transition-all flex items-center gap-2 cursor-pointer shrink-0 active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
        >
          <Plus className="w-4 h-4" />
          <span>{dict.dash_notes_add_btn}</span>
        </button>
      </div>

      {isLoading ? (
        <div className="p-8 text-center text-xs text-[#6E655F] dark:text-[#A89F96] flex items-center justify-center gap-2">
          <Loader2 className="w-4 h-4 animate-spin text-[#B85D36]" />
          <span>
            {dict.ui_loading_study_notes}
          </span>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {notes.map((note) => (
            <div
              key={note.id}
              className="surface-card-interactive rounded-[20px] p-5 sm:p-6 flex flex-col justify-between space-y-4"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="px-2.5 py-0.5 rounded-full bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[11px] font-medium text-[#B85D36] dark:text-[#E08A63] truncate">
                    {note.courseTitle}
                  </span>
                  <TarhakDeleteButton
                    onConfirmDelete={() => handleDeleteNote(note.id)}
                    deleteText={dict.dash_notes_del_title || 'حذف'}
                    cancelText={dict.ui_cancel || 'لغو'}
                    countdownSeconds={3}
                    iconOnly
                  />
                </div>
                <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">{note.title}</h3>
                <p className="text-xs text-[#6E655F] dark:text-[#A89F96] leading-[1.75] text-start">
                  {note.content}
                </p>
              </div>

              <div className="pt-3 border-t border-[#E6DFD5]/60 dark:border-[#2A2622] flex justify-between text-[11px] text-[#8C827A] dark:text-[#A89F96] font-num tabular-nums">
                <span>
                  {dict.ui_date}
                  {formatNoteDate(note.date)}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      <AnimatePresence>
        {isModalOpen && (
          <motion.div
            key="add-note-backdrop"
            role="dialog"
            aria-modal="true"
            aria-labelledby="add-note-modal-title"
            initial={reduceMotion ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={reduceMotion ? undefined : { opacity: 0 }}
            transition={{ duration: reduceMotion ? 0 : 0.18 }}
            className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4"
          >
            <motion.div
              key="add-note-card"
              initial={reduceMotion ? false : { opacity: 0, scale: 0.94, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={reduceMotion ? undefined : { opacity: 0, scale: 0.94, y: 12 }}
              transition={reduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 420, damping: 32 }}
              className="surface-card rounded-[24px] max-w-md w-full p-6 space-y-4 text-start shadow-xl"
            >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/60 dark:border-[#2A2622] pb-3">
              <h3 id="add-note-modal-title" className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                {dict.ui_add_new_study_note}
              </h3>
              <button
                type="button"
                aria-label={dict.ui_close || 'بستن'}
                onClick={() => setIsModalOpen(false)}
                className="w-8 h-8 rounded-lg text-[#8C827A] hover:text-[#1F1A17] dark:hover:text-[#FAF7F2] flex items-center justify-center cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/40"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleAddNote} className="space-y-3">
              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.ui_related_course_id_title}
                </label>
                <input
                  type="text"
                  value={newCourse}
                  onChange={(e) => setNewCourse(e.target.value)}
                  dir="rtl" style={{ unicodeBidi: "plaintext" }} className="w-full px-3 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#1F1A17] border border-[#E6DFD5] dark:border-[#22242A] text-xs outline-none focus:border-[#B85D36] font-dana"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.ui_note_topic_title}
                </label>
                <input
                  type="text"
                  placeholder={
                    dict.ui_e_g_the_circularity_problem_in_definin
                  }
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  dir="rtl" style={{ unicodeBidi: "plaintext" }} className="w-full px-3 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#1F1A17] border border-[#E6DFD5] dark:border-[#22242A] text-xs outline-none focus:border-[#B85D36] font-dana"
                  required
                />
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.ui_analytical_content}
                </label>
                <textarea
                  rows={4}
                  placeholder={
                    dict.ui_key_insights_expounded_by_the_professo
                  }
                  value={newContent}
                  onChange={(e) => setNewContent(e.target.value)}
                  dir="rtl" style={{ unicodeBidi: "plaintext" }} className="w-full px-3 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#1F1A17] border border-[#E6DFD5] dark:border-[#22242A] text-xs outline-none focus:border-[#B85D36] font-dana"
                  required
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-[#E6DFD5] dark:border-[#22242A] text-xs text-zinc-600 dark:text-zinc-400 cursor-pointer"
                >
                  {dict.ui_cancel}
                </button>
                <button
                  type="submit"
                  disabled={isSaving}
                  className="inline-flex items-center gap-2 px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-[#F7F4EF] text-xs font-bold cursor-pointer disabled:opacity-60"
                >
                  {isSaving && <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />}
                  <span>
                    {isSaving
                      ? dict.ui_saving
                      : dict.ui_save_note}
                  </span>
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
